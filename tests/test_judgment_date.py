from nzcaseparse.layout import Line
from nzcaseparse.metadata.judgment_date import split_judgment_date
from nzcaseparse.metadata.label_blocks import LabelScan
from nzcaseparse.metadata.model import Metadata
from tests.factories import word

APPEAL = "IN THE COURT OF APPEAL OF NEW ZEALAND"
HIGH = "IN THE HIGH COURT OF NEW ZEALAND"
SUPREME = "IN THE SUPREME COURT OF NEW ZEALAND"


def _line(text, top=100.0, page=1):
    return Line(page=page, elements=[word(text, 113.0, top, width=len(text) * 6, page=page)])


def _md(court=APPEAL, judgment=None, hearing=None, other_labels=None, unverified=()):
    md = Metadata()
    if court:
        md.set("court", court, [_line(court, 50.0)])
    if judgment:
        md.set("judgment_date", judgment, [_line(judgment, 200.0)])
    if hearing:
        md.set("hearing_date", hearing, [_line(hearing, 150.0)])
    if other_labels:
        md.fields["other_labels"] = md.fields.get("other_labels") or _other_labels(other_labels)
    md.unverified.extend(unverified)
    return md


def _other_labels(entries):
    from nzcaseparse.metadata.model import Field
    return Field(value=entries)


def _split(md, lines=(), papers_in_label=False):
    split_judgment_date(md, LabelScan(blocks={}, secondary=[], papers_in_judgment_label=papers_in_label), list(lines))
    return md


# -- which courts -----------------------------------------------------------

def test_the_supreme_court_is_never_touched():
    md = _split(_md(SUPREME, judgment="18 February 2016 at 3.00 pm"))
    assert md.fields["judgment_date"].value == "18 February 2016 at 3.00 pm"
    assert "judgment_time" not in md.fields


def test_a_missing_court_leaves_everything_alone():
    md = _split(_md(None, judgment="18 February 2016 at 3.00 pm"))
    assert md.fields["judgment_date"].value == "18 February 2016 at 3.00 pm"


def test_the_court_is_matched_in_any_case():
    md = _md("In the Court of Appeal of New Zealand", judgment="18 February 2016 at 3.00 pm")
    assert _split(md).fields["judgment_date"].value == "18 February 2016"


def test_the_high_court_is_split_too():
    md = _split(_md(HIGH, judgment="18 February 2016 at 3.00 pm"))
    assert md.fields["judgment_date"].value == "18 February 2016"


# -- date and time ----------------------------------------------------------

def test_a_time_is_split_off_the_date():
    md = _split(_md(judgment="18 February 2016 at 3.00 pm"))
    assert md.fields["judgment_date"].value == "18 February 2016"
    assert md.fields["judgment_time"].value == "3.00 pm"
    assert "on_the_papers" not in md.fields


def test_each_time_shape_is_taken():
    for printed, time in [("5 February 2019 at 12:30 pm", "12:30 pm"), ("11 March 2020 at 1 pm", "1 pm"),
                          ("11 March 2020 at 1 P.M.", "1 P.M.")]:
        assert _split(_md(judgment=printed)).fields["judgment_time"].value == time


def test_the_new_fields_reuse_the_judgment_dates_box():
    md = _md(judgment="18 February 2016 at 3.00 pm")
    original = md.fields["judgment_date"]
    _split(md)
    for name in ("judgment_date", "judgment_time"):
        assert (md.fields[name].page, md.fields[name].bbox, md.fields[name].boxes) == \
            (original.page, original.bbox, original.boxes)


def test_a_value_with_no_time_or_note_is_left_exactly_as_printed():
    md = _split(_md(judgment="18 February 2016"))
    assert md.fields["judgment_date"].value == "18 February 2016"
    assert "judgment_time" not in md.fields and "on_the_papers" not in md.fields


def test_a_value_the_pattern_does_not_match_whole_is_left_alone():
    md = _split(_md(judgment="18 February 2016 at 3.00 pm and more"))
    assert md.fields["judgment_date"].value == "18 February 2016 at 3.00 pm and more"
    assert "judgment_time" not in md.fields


def test_the_value_is_stripped_before_it_is_matched():
    md = _split(_md(judgment="  18 February 2016 at 3.00 pm  "))
    assert md.fields["judgment_date"].value == "18 February 2016"


# -- on the papers ----------------------------------------------------------

def test_a_note_after_the_time_gives_the_flag():
    md = _split(_md(judgment="4 February 2016 at 11.30 am (On the papers)"))
    assert md.fields["judgment_date"].value == "4 February 2016"
    assert md.fields["judgment_time"].value == "11.30 am"
    assert md.fields["on_the_papers"].value is True


def test_a_note_straight_after_the_date_gives_the_flag_and_no_time():
    md = _split(_md(judgment="15 July 2024 (On the papers)"))
    assert md.fields["judgment_date"].value == "15 July 2024"
    assert "judgment_time" not in md.fields
    assert md.fields["on_the_papers"].value is True


def test_a_note_with_a_trailing_colon_is_taken():
    md = _split(_md(judgment="15 July 2024 (on the papers):"))
    assert md.fields["on_the_papers"].value is True


def test_the_flag_from_the_value_reuses_the_judgment_dates_box():
    md = _md(judgment="15 July 2024 (On the papers)")
    original = md.fields["judgment_date"]
    _split(md)
    assert (md.fields["on_the_papers"].page, md.fields["on_the_papers"].bbox) == (original.page, original.bbox)


def test_the_judgment_label_saying_papers_gives_the_flag_with_the_date_unchanged():
    md = _split(_md(judgment="15 July 2024"), papers_in_label=True)
    assert md.fields["on_the_papers"].value is True
    assert md.fields["judgment_date"].value == "15 July 2024"


def test_the_label_flag_needs_a_judgment_date():
    md = _split(_md(), papers_in_label=True)
    assert "on_the_papers" not in md.fields


def test_the_label_flag_is_ignored_for_the_supreme_court():
    md = _split(_md(SUPREME, judgment="15 July 2024"), papers_in_label=True)
    assert "on_the_papers" not in md.fields


def test_a_note_in_another_labels_value_gives_the_flag_boxed_on_that_entry():
    entry = {"label": "Reasons", "value": "(On the papers) 26 August 2024", "page": 2, "bbox": (1.0, 2.0, 3.0, 4.0)}
    md = _split(_md(judgment="16 August 2024", other_labels=[entry]))
    flag = md.fields["on_the_papers"]
    assert flag.value is True
    assert (flag.page, flag.bbox, flag.boxes) == (2, (1.0, 2.0, 3.0, 4.0), [{"page": 2, "bbox": (1.0, 2.0, 3.0, 4.0)}])


def test_the_first_other_label_that_says_papers_is_used():
    first = {"label": "A", "value": "(on the papers) 1 May 2024", "page": 1, "bbox": (1.0, 1.0, 2.0, 2.0)}
    second = {"label": "B", "value": "(On the papers)", "page": 2, "bbox": (3.0, 3.0, 4.0, 4.0)}
    md = _split(_md(judgment="16 August 2024", other_labels=[first, second]))
    assert md.fields["on_the_papers"].page == 1


def test_a_papers_phrase_without_brackets_in_another_label_is_not_the_note():
    entry = {"label": "Reasons", "value": "on the papers", "page": 1, "bbox": (1.0, 1.0, 2.0, 2.0)}
    assert "on_the_papers" not in _split(_md(judgment="16 August 2024", other_labels=[entry])).fields


def test_another_label_that_does_not_say_papers_gives_no_flag():
    entry = {"label": "Reissued", "value": "5 May 2020", "page": 1, "bbox": (1.0, 1.0, 2.0, 2.0)}
    assert "on_the_papers" not in _split(_md(judgment="16 August 2024", other_labels=[entry])).fields


def test_a_papers_note_as_the_hearing_value_becomes_the_flag_and_the_hearing_goes():
    for note in ["On the papers", "(On the papers)", "(Determined on the papers)", "On the papers at Auckland"]:
        md = _md(HIGH, judgment="15 July 2024", hearing=note)
        hearing = md.fields["hearing_date"]
        _split(md)
        assert "hearing_date" not in md.fields
        assert md.fields["on_the_papers"].value is True
        assert (md.fields["on_the_papers"].page, md.fields["on_the_papers"].bbox) == (hearing.page, hearing.bbox)


def test_a_real_hearing_date_stays():
    md = _split(_md(judgment="15 July 2024", hearing="3 May 2024"))
    assert md.fields["hearing_date"].value == "3 May 2024"


def test_the_hearing_note_does_not_replace_a_flag_already_set():
    md = _md(judgment="15 July 2024 (On the papers)", hearing="On the papers")
    judgment_box = md.fields["judgment_date"].bbox
    _split(md)
    assert md.fields["on_the_papers"].bbox == judgment_box
    assert "hearing_date" not in md.fields


def test_a_line_that_is_only_the_note_gives_the_flag_boxed_on_that_line():
    note = _line("On the papers", top=80.0)
    md = _split(_md(HIGH, judgment="15 July 2024"), lines=[_line("Smith J", 60.0), note])
    flag = md.fields["on_the_papers"]
    assert flag.value is True and flag.bbox == note.bbox and flag.page == 1


def test_the_first_such_line_is_used():
    first, second = _line("On the papers", top=80.0), _line("(On the papers)", top=90.0)
    assert _split(_md(judgment="15 July 2024"), lines=[first, second]).fields["on_the_papers"].bbox == first.bbox


def test_a_papers_phrase_inside_a_longer_line_is_not_a_note():
    md = _split(_md(judgment="15 July 2024"), lines=[_line("determined on the papers by Smith J")])
    assert "on_the_papers" not in md.fields


def test_a_papers_line_is_ignored_for_the_supreme_court():
    md = _split(_md(SUPREME, judgment="15 July 2024"), lines=[_line("On the papers")])
    assert "on_the_papers" not in md.fields


# -- hearing_date and unverified -------------------------------------------

def test_a_decision_on_the_papers_takes_a_missing_hearing_date_off_unverified():
    md = _md(judgment="15 July 2024 (On the papers)", unverified=["hearing_date", "counsel"])
    _split(md)
    assert md.unverified == ["counsel"]


def test_a_hearing_date_stays_unverified_when_there_is_no_flag():
    md = _md(judgment="15 July 2024", unverified=["hearing_date"])
    _split(md)
    assert md.unverified == ["hearing_date"]


def test_an_unverified_hearing_date_is_left_when_the_hearing_date_is_present():
    md = _md(judgment="15 July 2024 (On the papers)", hearing="3 May 2024", unverified=["hearing_date"])
    _split(md)
    assert md.unverified == ["hearing_date"]


def test_with_no_judgment_date_and_no_note_nothing_changes():
    md = _split(_md(unverified=["hearing_date"]))
    assert md.fields.keys() == {"court"} and md.unverified == ["hearing_date"]


# -- cases that pin one rule each -------------------------------------------

def test_a_plain_date_is_left_exactly_as_printed_even_with_spaces_round_it():
    assert _split(_md(judgment=" 18 February 2016 ")).fields["judgment_date"].value == " 18 February 2016 "


def test_a_time_needs_a_space_before_at_and_after_it():
    for printed in ["18 February 2016at 3.00 pm", "18 February 2016 at3.00 pm"]:
        md = _split(_md(judgment=printed))
        assert md.fields["judgment_date"].value == printed and "judgment_time" not in md.fields


def test_the_note_may_follow_the_date_with_no_space():
    assert _split(_md(judgment="15 July 2024(On the papers)")).fields["judgment_date"].value == "15 July 2024"


def test_the_note_is_taken_without_its_colon_too():
    assert _split(_md(judgment="15 July 2024 (On the papers)")).fields["on_the_papers"].value is True


def test_the_flag_from_the_value_is_not_replaced_by_another_labels_note():
    entry = {"label": "Reasons", "value": "(On the papers)", "page": 2, "bbox": (1.0, 2.0, 3.0, 4.0)}
    md = _md(judgment="15 July 2024 (On the papers)", other_labels=[entry])
    judgment_box = md.fields["judgment_date"].bbox
    assert _split(md).fields["on_the_papers"].bbox == judgment_box


def test_the_note_is_found_anywhere_in_another_labels_value():
    entry = {"label": "Reasons", "value": "26 August 2024 (On the papers)", "page": 2, "bbox": (1.0, 2.0, 3.0, 4.0)}
    assert _split(_md(judgment="16 August 2024", other_labels=[entry])).fields["on_the_papers"].page == 2


def test_a_hearing_value_with_spaces_round_the_note_still_counts_as_the_note():
    md = _split(_md(judgment="15 July 2024", hearing="  On the papers  "))
    assert "hearing_date" not in md.fields and md.fields["on_the_papers"].value is True


def test_the_flag_from_the_value_is_not_replaced_by_a_note_line():
    md = _md(judgment="15 July 2024 (On the papers)")
    judgment_box = md.fields["judgment_date"].bbox
    assert _split(md, lines=[_line("On the papers", top=80.0)]).fields["on_the_papers"].bbox == judgment_box
