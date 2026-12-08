from nzcaseparse.metadata.hc_front_page import set_hc_front_page
from nzcaseparse.metadata.model import Metadata
from tests.factories import make_doc, word

HC = "IN THE HIGH COURT OF NEW ZEALAND"


def _line(text, top, x0=100.0, page=1):
    return word(text, x0, top, width=len(text) * 6, page=page)


def _run(elements, court=HC):
    md = Metadata()
    if court:
        md.set("court", court)
    set_hc_front_page(make_doc({1: elements}), md)
    return md


def _value(md, name):
    return md.fields[name].value if name in md.fields else None


# which courts


def test_nothing_is_set_for_another_court():
    md = _run([_line("TĀMAKI MAKAURAU ROHE", 100.0), _line("UNDER the Act", 130.0)],
              court="IN THE COURT OF APPEAL OF NEW ZEALAND")
    assert list(md.fields) == ["court"]


def test_nothing_is_set_with_no_court():
    assert _run([_line("TĀMAKI MAKAURAU ROHE", 100.0)], court=None).fields == {}


def test_the_court_is_matched_in_any_case():
    md = _run([_line("TĀMAKI MAKAURAU ROHE", 100.0)], court="in the High Court of New Zealand")
    assert _value(md, "registry_reo") == "TĀMAKI MAKAURAU ROHE"


# registry_reo


def test_the_rohe_line_is_the_registry_reo_boxed_on_itself():
    md = _run([_line("I TE KŌTI MATUA O AOTEAROA", 90.0), _line("TĀMAKI MAKAURAU ROHE", 110.0)])
    field = md.fields["registry_reo"]
    assert field.value == "TĀMAKI MAKAURAU ROHE"
    assert field.bbox == (100.0, 110.0, 100.0 + 20 * 6, 110.0 + 12 * 1.15)


def test_the_first_rohe_line_wins():
    md = _run([_line("TĀMAKI MAKAURAU ROHE", 100.0), _line("WHANGANUI-A-TARA ROHE", 120.0)])
    assert _value(md, "registry_reo") == "TĀMAKI MAKAURAU ROHE"


def test_a_hyphen_and_an_apostrophe_are_allowed_in_the_rohe_name():
    assert _value(_run([_line("WHANGANUI-A-TARA ROHE", 100.0)]), "registry_reo") == "WHANGANUI-A-TARA ROHE"
    assert _value(_run([_line("TE WHANGANUI O ’ORO ROHE", 100.0)]), "registry_reo") is not None


def test_a_rohe_line_in_lower_case_is_not_the_registry_reo():
    assert _value(_run([_line("Tāmaki Makaurau Rohe", 100.0)]), "registry_reo") is None


def test_a_line_that_only_ends_in_rohe_inside_a_word_is_not_the_registry_reo():
    assert _value(_run([_line("AUCKLAND MAROHE", 100.0)]), "registry_reo") is None


def test_the_rohe_line_may_be_anywhere_on_page_one_even_after_the_front_matter_ends():
    md = _run([_line("JUDGMENT OF THE COURT", 100.0), _line("TĀMAKI MAKAURAU ROHE", 130.0)])
    assert _value(md, "registry_reo") == "TĀMAKI MAKAURAU ROHE"


def test_a_page_with_no_rohe_line_leaves_the_field_out_and_not_unverified():
    md = _run([_line("AUCKLAND REGISTRY", 100.0)])
    assert "registry_reo" not in md.fields
    assert md.unverified == []


def test_only_page_one_is_read():
    md = Metadata()
    md.set("court", HC)
    set_hc_front_page(make_doc({1: [_line("AUCKLAND REGISTRY", 100.0)], 2: [_line("TĀMAKI MAKAURAU ROHE", 100.0)]}), md)
    assert "registry_reo" not in md.fields


# intituling_heading


def test_an_under_clause_is_a_label_and_its_text():
    md = _run([_line("UNDER the Companies Act 1993", 100.0)])
    assert _value(md, "intituling_heading") == [{"label": "UNDER", "text": "the Companies Act 1993"}]


def test_an_in_the_matter_clause_is_a_label_and_its_subject():
    md = _run([_line("IN THE MATTER OF an application by SMITH", 100.0)])
    assert _value(md, "intituling_heading") == [{"label": "IN THE MATTER OF", "text": "an application by SMITH"}]


def test_an_in_the_estate_clause_is_one_too():
    md = _run([_line("IN THE ESTATE OF JONES", 100.0)])
    assert _value(md, "intituling_heading") == [{"label": "IN THE ESTATE OF", "text": "JONES"}]


def test_a_leading_and_is_part_of_the_match_but_not_the_label():
    md = _run([_line("AND IN THE MATTER OF a trust", 100.0)])
    assert _value(md, "intituling_heading") == [{"label": "IN THE MATTER OF", "text": "a trust"}]


def test_whitespace_inside_a_label_is_collapsed():
    md = _run([_line("UNDER   THE Companies Act", 100.0)])
    assert _value(md, "intituling_heading") == [{"label": "UNDER THE", "text": "Companies Act"}]


def test_a_label_with_no_text_has_an_empty_text():
    md = _run([_line("IN THE MATTER OF", 100.0)])
    assert _value(md, "intituling_heading") == [{"label": "IN THE MATTER OF", "text": ""}]


def test_an_indented_line_under_a_clause_continues_it():
    md = _run([_line("IN THE MATTER OF the bankruptcy", 100.0), _line("of JOHN SMITH", 114.0, x0=130.0)])
    assert _value(md, "intituling_heading") == [{"label": "IN THE MATTER OF", "text": "the bankruptcy of JOHN SMITH"}]


def test_a_line_at_the_clauses_own_left_edge_does_not_continue_it():
    md = _run([_line("IN THE MATTER OF the bankruptcy", 100.0), _line("of JOHN SMITH", 114.0, x0=100.0)])
    assert _value(md, "intituling_heading")[0]["text"] == "the bankruptcy"


def test_a_line_just_inside_the_indent_does_not_continue_it_and_one_just_past_does():
    inside = _run([_line("UNDER the Act", 100.0), _line("more", 114.0, x0=120.0)])
    past = _run([_line("UNDER the Act", 100.0), _line("more", 114.0, x0=120.5)])
    assert _value(inside, "intituling_heading")[0]["text"] == "the Act"
    assert _value(past, "intituling_heading")[0]["text"] == "the Act more"


def test_a_continuation_stops_at_the_next_clause():
    md = _run([_line("UNDER the Act", 100.0), _line("IN THE MATTER OF X", 114.0, x0=140.0)])
    assert [c["label"] for c in _value(md, "intituling_heading")] == ["UNDER", "IN THE MATTER OF"]


def test_a_continuation_stops_at_between_and_and_a_label_and_a_role():
    for stop in ("BETWEEN SMITH", "AND JONES", "Counsel: A B Smith", "First Respondent"):
        md = _run([_line("UNDER the Act", 100.0), _line(stop, 114.0, x0=140.0)])
        assert _value(md, "intituling_heading")[0]["text"] == "the Act", stop


def test_two_clauses_give_two_entries_in_order():
    md = _run([_line("UNDER the Act", 100.0), _line("IN THE MATTER OF X", 130.0)])
    assert _value(md, "intituling_heading") == [{"label": "UNDER", "text": "the Act"},
                                                 {"label": "IN THE MATTER OF", "text": "X"}]


def test_the_field_is_boxed_on_the_clause_and_its_continuation():
    md = _run([_line("UNDER the Act", 100.0), _line("more", 114.0, x0=140.0)])
    assert md.fields["intituling_heading"].bbox == (100.0, 100.0, 178.0, 114.0 + 12 * 1.15)


def test_the_front_matter_ends_at_a_label_and_a_later_clause_is_not_read():
    md = _run([_line("UNDER the Act", 100.0), _line("Hearing: 1 May 2020", 130.0), _line("IN THE MATTER OF X", 160.0)])
    assert [c["label"] for c in _value(md, "intituling_heading")] == ["UNDER"]


def test_every_front_matter_end_label_stops_the_scan():
    for end in ("Counsel: A", "Appearance: A", "Appearances: A", "Representation: A", "Judgment: 1 May 2020",
                "Court: x", "Date of Judgment: 1 May 2020", "JUDGMENT OF THE COURT"):
        md = _run([_line(end, 100.0), _line("UNDER the Act", 130.0)])
        assert "intituling_heading" not in md.fields, end


def test_a_line_that_merely_starts_with_a_label_word_does_not_end_the_front_matter():
    md = _run([_line("Counsellor", 100.0), _line("UNDER the Act", 130.0)])
    assert _value(md, "intituling_heading") == [{"label": "UNDER", "text": "the Act"}]


def test_a_page_with_no_clause_leaves_the_field_out():
    md = _run([_line("AUCKLAND REGISTRY", 100.0)])
    assert "intituling_heading" not in md.fields
    assert md.unverified == []


# gaps found by mutation


def test_text_after_rohe_on_the_line_means_it_is_not_the_registry_reo():
    assert _value(_run([_line("TĀMAKI MAKAURAU ROHE REGISTRY", 100.0)]), "registry_reo") is None


def test_a_rohe_name_may_start_with_a_macron_letter():
    assert _value(_run([_line("ĀWHINA ROHE", 100.0)]), "registry_reo") == "ĀWHINA ROHE"


def test_a_continuation_stops_at_a_label_line_of_any_length_up_to_thirty_letters():
    for label in ("No: 5", "Reissued: 5 May 2020", "A" + "b" * 30 + ": x"):
        md = _run([_line("UNDER the Act", 100.0), _line(label, 114.0, x0=140.0)])
        assert _value(md, "intituling_heading")[0]["text"] == "the Act", label


def test_a_line_with_a_longer_label_like_start_is_a_continuation():
    md = _run([_line("UNDER the Act", 100.0), _line("A" + "b" * 31 + ": x", 114.0, x0=140.0)])
    assert _value(md, "intituling_heading")[0]["text"] == "the Act " + "A" + "b" * 31 + ": x"


def test_a_word_that_only_starts_with_under_is_not_a_clause():
    assert "intituling_heading" not in _run([_line("UNDERTAKING by the bank", 100.0)]).fields


def test_a_clause_with_no_text_does_not_start_its_text_with_a_space():
    md = _run([_line("IN THE MATTER OF", 100.0), _line("the Act", 114.0, x0=140.0)])
    assert _value(md, "intituling_heading") == [{"label": "IN THE MATTER OF", "text": "the Act"}]


def test_a_hearing_label_may_have_a_space_before_its_colon():
    md = _run([_line("Hearing : 1 May 2020", 100.0), _line("UNDER the Act", 130.0)])
    assert "intituling_heading" not in md.fields


def test_the_date_of_judgment_label_may_have_a_lower_case_j():
    md = _run([_line("Date of judgment: 1 May 2020", 100.0), _line("UNDER the Act", 130.0)])
    assert "intituling_heading" not in md.fields


def test_a_word_that_only_starts_with_judgment_does_not_end_the_front_matter():
    md = _run([_line("JUDGMENTS PENDING", 100.0), _line("UNDER the Act", 130.0)])
    assert _value(md, "intituling_heading") == [{"label": "UNDER", "text": "the Act"}]
