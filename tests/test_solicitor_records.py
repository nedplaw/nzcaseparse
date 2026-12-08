from nzcaseparse.solicitor_records import add_solicitors, above_appendix, boxes_provenance


def _record(firm, page=1, top=100.0, party="the Appellant", **extra):
    return {"firm or name": firm, "for": party, "_page": page, "_boxes": [(10.0, top, 200.0, top + 10)], **extra}


def _appendix(page, top):
    return {"boxes": [{"page": page, "bbox": [10, top, 200, top + 10]}]}


def test_no_appendix_keeps_every_record():
    records = [_record("A", 3)]
    assert above_appendix(records, []) == records


def test_no_records_gives_no_records():
    assert above_appendix([], [_appendix(2, 50)]) == []


def test_records_below_the_first_appendix_title_are_dropped_when_some_are_above():
    above, below = _record("A", 1, 700), _record("B", 2, 80)
    assert above_appendix([above, below], [_appendix(2, 50)]) == [above]


def test_when_every_record_is_below_the_title_all_are_kept():
    records = [_record("A", 3, 10), _record("B", 3, 30)]
    assert above_appendix(records, [_appendix(2, 50)]) == records


def test_a_record_on_the_title_page_is_compared_by_top():
    before, after = _record("A", 2, 49.9), _record("B", 2, 50.1)
    assert above_appendix([before, after], [_appendix(2, 50)]) == [before]


def test_a_record_exactly_at_the_title_is_not_above_it():
    at, earlier = _record("A", 2, 50.0), _record("B", 1, 5.0)
    assert above_appendix([at, earlier], [_appendix(2, 50)]) == [earlier]


def test_only_the_first_appendix_matters():
    kept, dropped = _record("A", 1), _record("B", 3)
    assert above_appendix([kept, dropped], [_appendix(2, 50), _appendix(4, 50)]) == [kept]


def test_a_record_with_no_boxes_sits_at_the_top_of_its_page():
    assert above_appendix([_record("A", 2, 0.0, **{"_boxes": []}), _record("B", 3)], [_appendix(2, 50)]) == [
        _record("A", 2, 0.0, **{"_boxes": []})]


def test_the_position_is_the_highest_box_of_a_record():
    two = _record("A", 2, 0, **{"_boxes": [(1, 90.0, 2, 95.0), (1, 40.0, 2, 45.0)]})
    other = _record("B", 1, 5)
    assert above_appendix([two, other], [_appendix(2, 50)]) == [two, other]


def test_provenance_is_the_first_page_box_when_the_trailer_is_on_one_page():
    prov = boxes_provenance([_record("A", 4, 100), _record("B", 4, 120)])
    assert prov == {"page": 4, "bbox": (10.0, 100.0, 200.0, 130)}


def test_provenance_lists_a_box_per_page_when_the_trailer_crosses_pages():
    prov = boxes_provenance([_record("B", 5, 20), _record("A", 4, 100)])
    assert prov["page"] == 4 and prov["bbox"] == (10.0, 100.0, 200.0, 110)
    assert prov["boxes"] == [{"page": 4, "bbox": (10.0, 100.0, 200.0, 110)},
                             {"page": 5, "bbox": (10.0, 20.0, 200.0, 30)}]


def test_provenance_of_one_page_has_no_boxes_key():
    assert "boxes" not in boxes_provenance([_record("A")])


def test_no_records_leaves_the_metadata_alone():
    metadata = {}
    add_solicitors(metadata, [])
    assert metadata == {}


def test_solicitors_are_written_with_firm_and_party_only_and_a_provenance_entry():
    metadata = {"provenance": {}}
    add_solicitors(metadata, [_record("Smith & Co, Auckland", 2, party="the Appellant")])
    assert metadata["solicitors"] == [{"firm or name": "Smith & Co, Auckland", "for": "the Appellant"}]
    assert metadata["provenance"]["solicitors"] == {"page": 2, "bbox": (10.0, 100.0, 200.0, 110)}


def test_the_provenance_dict_is_made_when_missing():
    metadata = {}
    add_solicitors(metadata, [_record("A")])
    assert "solicitors" in metadata["provenance"]


def test_a_firm_given_twice_for_the_same_party_is_written_once():
    metadata = {}
    add_solicitors(metadata, [_record("A"), _record("A"), _record("A", party="the Respondent"), _record("B")])
    assert [(s["firm or name"], s["for"]) for s in metadata["solicitors"]] == [
        ("A", "the Appellant"), ("A", "the Respondent"), ("B", "the Appellant")]


def test_the_provenance_covers_the_duplicates_too():
    metadata = {}
    add_solicitors(metadata, [_record("A", 1, 100), _record("A", 1, 300)])
    assert metadata["provenance"]["solicitors"]["bbox"] == (10.0, 100.0, 200.0, 310)


def test_party_none_is_kept():
    metadata = {}
    add_solicitors(metadata, [_record("A", party=None)])
    assert metadata["solicitors"] == [{"firm or name": "A", "for": None}]


def test_copy_to_records_go_to_their_own_field():
    metadata = {}
    add_solicitors(metadata, [_record("A"), _record("Registrar", 2, party=None, kind="copy_to")])
    assert metadata["solicitors"] == [{"firm or name": "A", "for": "the Appellant"}]
    assert metadata["copy_to"] == [{"firm or name": "Registrar", "for": None}]
    assert metadata["provenance"]["copy_to"] == {"page": 2, "bbox": (10.0, 100.0, 200.0, 110)}
    assert metadata["provenance"]["solicitors"]["page"] == 1


def test_copy_to_alone_sets_no_solicitors_field():
    metadata = {}
    add_solicitors(metadata, [_record("R", kind="copy_to")])
    assert "solicitors" not in metadata and "solicitors" not in metadata["provenance"]


def test_copy_to_records_are_not_de_duplicated():
    metadata = {}
    add_solicitors(metadata, [_record("R", kind="copy_to"), _record("R", kind="copy_to")])
    assert len(metadata["copy_to"]) == 2


def test_a_solicitors_provenance_already_present_is_kept_alongside():
    metadata = {"provenance": {"court": {"page": 1}}}
    add_solicitors(metadata, [_record("A")])
    assert "court" in metadata["provenance"]


def test_provenance_takes_every_box_of_a_record_on_a_page():
    record = _record("A", 1, 100, **{"_boxes": [(10.0, 100.0, 200.0, 110.0), (10.0, 300.0, 250.0, 310.0)]})
    assert boxes_provenance([record])["bbox"] == (10.0, 100.0, 250.0, 310.0)


def test_no_records_and_an_appendix_gives_no_records():
    assert above_appendix([], [_appendix(2, 50)]) == []
