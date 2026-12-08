import pytest

from nzcaseparse.layout import Line
from nzcaseparse.metadata.label_blocks import LabelBlock, LabelScan, SecondaryLabel
from nzcaseparse.metadata.label_fields import set_court_and_date_fields
from nzcaseparse.metadata.model import Metadata
from tests.factories import word

SUPREME = "IN THE SUPREME COURT OF NEW ZEALAND"
HIGH = "IN THE HIGH COURT OF NEW ZEALAND"


def _line(text, top=100.0, page=1):
    return Line(page=page, elements=[word(text, 113.0, top, width=len(text) * 6, page=page)])


def _block(*texts, top=100.0):
    lines = [_line(text, top + 14 * i) for i, text in enumerate(texts)]
    return LabelBlock(values=list(texts), lines=lines)


def _secondary(label, *texts, top=300.0):
    lines = [_line(text, top + 14 * i) for i, text in enumerate(texts)]
    return SecondaryLabel(label=label, values=list(texts), lines=lines)


def _fields(court_line=SUPREME, **blocks):
    secondary = blocks.pop("secondary", [])
    md = Metadata()
    if court_line:
        md.set("court", court_line, [_line(court_line, 50.0)])
    scan = LabelScan(blocks=blocks, secondary=secondary)
    set_court_and_date_fields(md, scan)
    return md, scan


# -- coram ------------------------------------------------------------------

def test_coram_is_the_court_block_split_into_judges():
    md, _ = _fields(**{"court": _block("Elias CJ, Tipping J and McGrath J")})
    assert md.fields["coram"].value == ["Elias CJ", "Tipping J", "McGrath J"]


def test_coram_is_boxed_over_the_court_blocks_lines():
    block = _block("Elias CJ", "Tipping J")
    md, _ = _fields(**{"court": block})
    assert md.fields["coram"].value == ["Elias CJ", "Tipping J"]
    assert md.fields["coram"].bbox == (min(l.bbox[0] for l in block.lines), block.lines[0].bbox[1],
                                      max(l.bbox[2] for l in block.lines), block.lines[-1].bbox[3])


def test_with_no_court_block_coram_is_unverified():
    md, _ = _fields()
    assert md.unverified == ["coram", "hearing_date", "judgment_date"]


# -- hearing and judgment dates -------------------------------------------------

def test_the_dates_are_the_block_values_joined_with_spaces():
    md, _ = _fields(hearing=_block("14", "May 2015"), judgment=_block("3 June 2015"))
    assert md.fields["hearing_date"].value == "14 May 2015"
    assert md.fields["judgment_date"].value == "3 June 2015"


def test_a_date_is_boxed_over_its_lines():
    block = _block("3 June 2015")
    md, _ = _fields(judgment=block)
    assert (md.fields["judgment_date"].page, md.fields["judgment_date"].bbox) == (1, block.lines[0].bbox)


def test_a_missing_hearing_is_unverified_and_the_judgment_still_read():
    md, _ = _fields(judgment=_block("3 June 2015"))
    assert "hearing_date" in md.unverified and "judgment_date" in md.fields


def test_a_block_with_only_blank_values_is_unverified():
    md, _ = _fields(hearing=_block(""), judgment=_block("3 June 2015"))
    assert "hearing_date" in md.unverified


# -- the judgment date from a secondary label -----------------------------------

@pytest.mark.parametrize("label", [
    "Effective date of judgment", "Effective Date of Judgment", "Sentence", "Date", "Judgment Result",
    "Judgment No (2)", "Judgment (No 2)", "Judgment No. 2", "Judgment (No. 12)", "Judgment No 2",
])
def test_a_secondary_label_stands_in_for_a_missing_judgment_label(label):
    entry = _secondary(label, "9 August 2012")
    md, scan = _fields(secondary=[entry])
    assert md.fields["judgment_date"].value == "9 August 2012"
    assert scan.secondary == []


def test_a_stand_in_label_is_matched_after_squeezing_its_spaces():
    md, _ = _fields(secondary=[_secondary("Effective  date  of judgment", "9 August 2012")])
    assert md.fields["judgment_date"].value == "9 August 2012"


def test_a_real_judgment_label_is_never_replaced_by_a_stand_in():
    entry = _secondary("Effective date of judgment", "9 August 2012")
    md, scan = _fields(judgment=_block("10 August 2012"), secondary=[entry])
    assert md.fields["judgment_date"].value == "10 August 2012"
    assert scan.secondary == [entry]


def test_the_first_matching_secondary_label_is_taken_and_the_others_kept():
    other = _secondary("Reissued", "x")
    first = _secondary("Sentence", "1 May 2020")
    second = _secondary("Date", "2 May 2020")
    md, scan = _fields(secondary=[other, first, second])
    assert md.fields["judgment_date"].value == "1 May 2020"
    assert scan.secondary == [other, second]


def test_the_stand_in_is_boxed_over_the_labels_own_lines():
    entry = _secondary("Sentence", "1 May 2020")
    md, _ = _fields(secondary=[entry])
    assert md.fields["judgment_date"].bbox == entry.lines[0].bbox


@pytest.mark.parametrize("label", ["Reasons", "Minute", "Judgment (Results)", "Judgment(Results)",
                                   "Sentencing Notes", "Sentenced", "Ruling"])
def test_the_high_court_has_more_stand_in_labels(label):
    md, scan = _fields(court_line=HIGH, secondary=[_secondary(label, "5 May 2024")])
    assert md.fields["judgment_date"].value == "5 May 2024"
    assert scan.secondary == []


@pytest.mark.parametrize("court", [SUPREME, "IN THE COURT OF APPEAL OF NEW ZEALAND", None])
def test_the_high_court_labels_do_not_stand_in_elsewhere(court):
    entry = _secondary("Reasons", "5 May 2024")
    md, scan = _fields(court_line=court, secondary=[entry])
    assert "judgment_date" in md.unverified
    assert scan.secondary == [entry]


def test_the_high_court_is_found_in_the_court_line_in_any_case():
    md, _ = _fields(court_line="in the high court of new zealand", secondary=[_secondary("Ruling", "5 May 2024")])
    assert md.fields["judgment_date"].value == "5 May 2024"


def test_a_stand_in_with_no_value_leaves_the_judgment_date_unverified():
    entry = _secondary("Sentence")
    md, scan = _fields(secondary=[entry])
    assert "judgment_date" in md.unverified
    assert scan.secondary == []


# -- the judgment date printed under the counsel lines ------------------------------

def test_an_unlabelled_date_under_the_counsel_lines_is_the_judgment_date():
    counsel = _block("A for the Appellant", "B for the Respondent", "3 June 2015")
    md, scan = _fields(counsel=counsel)
    assert md.fields["judgment_date"].value == "3 June 2015"
    assert md.fields["judgment_date"].bbox == counsel.lines[2].bbox
    assert scan.blocks["counsel"].values == ["A for the Appellant", "B for the Respondent"]
    assert scan.blocks["counsel"].lines == counsel.lines[:2]


def test_the_trailing_date_needs_other_counsel_lines_before_it():
    md, scan = _fields(counsel=_block("3 June 2015"))
    assert "judgment_date" in md.unverified
    assert scan.blocks["counsel"].values == ["3 June 2015"]


def test_the_trailing_date_must_be_a_whole_day_month_year():
    md, scan = _fields(counsel=_block("A for X", "Hearing on 3 June 2015"))
    assert "judgment_date" in md.unverified
    assert len(scan.blocks["counsel"].values) == 2


def test_a_trailing_date_is_ignored_when_there_is_a_judgment_label():
    md, scan = _fields(judgment=_block("4 June 2015"), counsel=_block("A for X", "3 June 2015"))
    assert md.fields["judgment_date"].value == "4 June 2015"
    assert len(scan.blocks["counsel"].values) == 2


def test_a_trailing_date_is_not_taken_when_values_and_lines_disagree_in_number():
    counsel = LabelBlock(values=["A for X", "3 June 2015"], lines=[_line("A for X")])
    md, scan = _fields(counsel=counsel)
    assert "judgment_date" in md.unverified
    assert len(scan.blocks["counsel"].values) == 2


def test_a_stand_in_label_wins_over_a_trailing_counsel_date():
    md, scan = _fields(secondary=[_secondary("Sentence", "1 May 2020")], counsel=_block("A for X", "3 June 2015"))
    assert md.fields["judgment_date"].value == "1 May 2020"
    assert len(scan.blocks["counsel"].values) == 2


def test_fields_are_set_in_the_order_coram_hearing_judgment():
    md, _ = _fields(**{"court": _block("Elias CJ")}, hearing=_block("1 May 2015"), judgment=_block("2 May 2015"))
    assert list(md.fields) == ["court", "coram", "hearing_date", "judgment_date"]


def test_only_the_first_of_three_matching_stand_in_labels_is_taken():
    first, between, second = _secondary("Sentence", "1 May 2020"), _secondary("Reissued", "x"), _secondary("Date", "2 May 2020")
    md, scan = _fields(secondary=[first, between, second])
    assert md.fields["judgment_date"].value == "1 May 2020"
    assert scan.secondary == [between, second]


def test_a_numbered_judgment_label_is_matched_in_any_case_and_padded_with_spaces():
    md, _ = _fields(secondary=[_secondary(" judgment (no 2) ", "9 August 2012")])
    assert md.fields["judgment_date"].value == "9 August 2012"


def test_a_counsel_block_of_one_entry_and_a_date_gives_the_date_and_leaves_one_entry():
    md, scan = _fields(counsel=_block("A for X", "3 June 2015"))
    assert md.fields["judgment_date"].value == "3 June 2015"
    assert scan.blocks["counsel"].values == ["A for X"]


def test_a_trailing_line_with_more_than_the_date_is_not_a_date():
    md, scan = _fields(counsel=_block("A for X", "3 June 2015 at 3.00 pm"))
    assert "judgment_date" in md.unverified
    assert len(scan.blocks["counsel"].values) == 2


def test_blank_lines_in_a_date_block_do_not_pad_the_date():
    md, _ = _fields(hearing=_block("", "14 May 2015"))
    assert md.fields["hearing_date"].value == "14 May 2015"
