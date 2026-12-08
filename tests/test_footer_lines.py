import pytest

from nzcaseparse.footer_lines import (
    FOOTER_SIGNATURE, FOOTER_SIGNATURE_ANY, REGISTRY_FOOTER, match_footer_run, match_leading_footer_run,
    strip_footer_lines)
from nzcaseparse.layout import Line
from tests.factories import word

# -- the footer signature ---------------------------------------------------

# Every shape of running footer, each with a " v " between the parties.
FOOTERS_WITH_V = [
    "SMITH v JONES [2020] NZSC 92 [30 January 2020]",
    "R v SMITH [2019] NZHC 23477 [9 December 2019]",
    "R v SMITH [2025] NZCA 14 [7 February 2025]",
    "BROWN V THE ATTORNEY-GENERAL SC SC CIV 25/2004 [17 February 2005]",
    "WHITE V THE SUPERINTENDENT, HOLDEN PRISON SC 13/2005 [19 May 2005]",
    "Alice Green V Public Trust SC SC 4/2005 []",
    "BLACK AND WHITE V R SC 30 & 32/2005 [27 July 2005]",
    "GREY V MINISTER OF HEALTH AND ANOTHER SC SC 38/2005  9 February 2006",
    "ADAMS V BAKER And Anor SC [15 February 2007]",
    "JANE DOE V THE RADIO NETWORK LIMITED HC CHCH CIV-2002-409-000725 [7 September 2012]",
    "PUBLIC TRUST V ROE HC AK CIV 2006-404-7873  17 December 2007",
    "R V LOWE HC HAM T20514  10 November 2005",
    "GAMMA AND DELTA V EPSILON LIMITED CA CA51/03 26 May 2003",
    "OMEGA V ZETA COA CA667/2008 [29 August 2012]",
    "BETA DISTRICT COUNCIL V ALPHA CA93/2009 20 September 2010",
]

# Footers with no " v ": the any-signature matches them, the one-line signature does not.
FOOTERS_WITHOUT_V = [
    "DAI [2024] NZSC 131 [2 October 2024]",
    "ESTATE OF JOHN DOE PMN CIV-2008-454-38  27 April 2010",
    "ESTATE OF JOHN ROE [2023] NZHC 2537 31 August 2023",
    "RE NZF MONEY LTD HC AK CIV-2012-404-5600 [25 October 2012]",
]

# Footnotes that cite a case. None ends in a bracketed date.
FOOTNOTES = [
    "Butcher v R [2015] NZCA 102 at [7].",
    "Smith v Jones CA51/03, 26 May 2003.",
    "R v Brown CA CA51/03 26 May 2003 at [12].",
    "Taito v Chief Executive CA CA225/04 19 September 2006.",
    "Smith v Jones HC WN CIV-2002-485-883 23 December 2003.",
    "Smith v Jones [2015] NZCA 102 [3 March 2015].",
]


@pytest.mark.parametrize("text", FOOTERS_WITH_V)
def test_a_footer_with_parties_matches_both_signatures(text):
    assert FOOTER_SIGNATURE.search(text), text
    assert FOOTER_SIGNATURE_ANY.search(text), text


@pytest.mark.parametrize("text", FOOTERS_WITHOUT_V)
def test_a_footer_with_no_v_matches_only_the_any_signature(text):
    assert FOOTER_SIGNATURE_ANY.search(text), text
    assert not FOOTER_SIGNATURE.search(text), text


@pytest.mark.parametrize("text", FOOTNOTES)
def test_a_footnote_citing_a_case_is_not_a_footer(text):
    assert not FOOTER_SIGNATURE.search(text), text
    assert not FOOTER_SIGNATURE_ANY.search(text), text


@pytest.mark.parametrize("text", ["R v SMITH [2019] NZDC 23477 [9 December 2019]", "R v SMITH [2025] NZEmpC 14 [7 February 2025]",
                                  "GEALE v HUTT CITY COUNCIL [2026] NZEnvC 117 [12 May 2026]"])
def test_a_lower_court_neutral_citation_footer_is_recognised(text):
    assert FOOTER_SIGNATURE_ANY.search(text)


def test_the_signatures_ignore_case():
    assert FOOTER_SIGNATURE.search("smith v jones [2020] nzsc 92 [30 january 2020]")


# -- match_footer_run -------------------------------------------------------

def _line(text, top, size=10.0, x0=113.0):
    return Line(page=1, elements=[word(text, x0, top, size=size, width=len(text) * 5)])


def _texts(run):
    return [ln.text for ln in run]


def test_an_empty_page_has_no_footer_run():
    assert match_footer_run([]) is None


def test_a_last_line_that_is_not_a_footer_has_no_run():
    assert match_footer_run([_line("An ordinary footnote.", 740), _line("Another footnote line.", 752)]) is None


def test_a_one_line_footer_is_matched():
    footer = _line("SMITH v JONES [2020] NZSC 92 [30 January 2020]", 770)
    run, text = match_footer_run([_line("Body text.", 300, size=12.0), footer])
    assert run == [footer]
    assert text == "SMITH v JONES [2020] NZSC 92 [30 January 2020]"


def test_a_footer_wrapped_over_two_lines_is_matched_whole_and_joined_with_a_space():
    rows = ["SMITH AND OTHERS v THE VERY LONG NAMED DEFENDANT LIMITED AND", "ANOTHER [2020] NZSC 92 [30 January 2020]"]
    run, text = match_footer_run([_line("Body text.", 300, size=12.0), _line(rows[0], 770), _line(rows[1], 781.5)])
    assert _texts(run) == rows
    assert text == " ".join(rows)


def test_a_footnote_line_far_above_the_footer_is_not_absorbed():
    footnote = _line("Smith v Jones [2015] NZCA 102 at [7].", 700)
    footer = _line("SMITH v JONES [2020] NZSC 92 [30 January 2020]", 770)
    run, _ = match_footer_run([footnote, footer])
    assert run == [footer]


def test_a_footnote_that_opens_just_above_a_one_line_footer_is_not_absorbed():
    # Close enough that only the "starts with a footnote number" guard keeps it out.
    footnote = Line(page=1, elements=[word("1", 113, 750, size=10.0, width=5),
                                      word("Smith v Jones [2015] NZCA 102.", 125, 750, size=10.0, width=150)])
    footer = _line("SMITH v JONES [2020] NZSC 92 [30 January 2020]", 765)
    run, _ = match_footer_run([footnote, footer])
    assert run == [footer]


def test_a_tight_three_line_wrap_with_overlapping_boxes_is_matched_whole():
    rows = ["SMITH AND OTHERS v THE VERY LONG NAMED", "DEFENDANT LIMITED AND SOME FURTHER PARTIES AND", "ANOTHER [2020] NZSC 92 [30 January 2020]"]
    lines = [_line(t, 760 + 10.0 * i) for i, t in enumerate(rows)]   # 10pt apart, 11.5pt tall: boxes overlap
    run, _ = match_footer_run(lines)
    assert _texts(run) == rows


def test_a_fourth_line_in_mixed_case_ends_the_run():
    rows = ["Some mixed case line above.", "SMITH AND OTHERS v THE VERY LONG NAMED", "DEFENDANT LIMITED AND SOME FURTHER PARTIES AND",
            "ANOTHER [2020] NZSC 92 [30 January 2020]"]
    lines = [_line(t, 750 + 10.5 * i) for i, t in enumerate(rows)]
    run, _ = match_footer_run(lines)
    assert _texts(run) == rows[1:]


def test_a_short_line_in_capitals_does_not_extend_a_three_line_run():
    rows = ["LTD", "SMITH AND OTHERS v THE VERY LONG NAMED", "DEFENDANT LIMITED AND SOME FURTHER PARTIES AND",
            "ANOTHER [2020] NZSC 92 [30 January 2020]"]
    run, _ = match_footer_run([_line(t, 750 + 10.5 * i) for i, t in enumerate(rows)])
    assert _texts(run) == rows[1:]


def test_a_lone_number_just_above_the_footer_is_part_of_the_run():
    page_number = Line(page=1, elements=[word("5", 300, 758, size=10.0, width=5)])
    footer = _line("SMITH v JONES [2020] NZSC 92 [30 January 2020]", 770)
    run, _ = match_footer_run([page_number, footer])
    assert run == [page_number, footer]


def test_a_run_whose_lines_exactly_touch_cannot_be_extended_past_two_lines():
    rows = ["SMITH AND OTHERS v THE VERY LONG NAMED", "DEFENDANT LIMITED AND SOME FURTHER PARTIES AND",
            "ANOTHER [2020] NZSC 92 [30 January 2020]"]
    lines = [_line(t, 750 + 11.5 * i) for i, t in enumerate(rows)]   # 11.5pt apart: a gap of exactly 0
    run, _ = match_footer_run(lines)
    assert _texts(run) == rows[1:]


def test_a_long_footer_in_capitals_runs_to_five_lines():
    rows = ["on a band A basis and usual disbursements.",
            "ALPHA BETA, GAMMA DELTA AND EPSILON ZETA",
            "BEING THE TRUSTEES OF THE ALPHA BETA FAMILY TRUST V THETA",
            "LTD A DULY INCORPORATED COMPANY AND IOTA KAPPA AND LAMBDA",
            "MU NU BEING THE TRUSTEES AND EXECUTORS OF THE ESTATE OF XI",
            "OMICRON  CA CA97/2008  28 July 2009"]
    lines = [_line(t, top, size=10.0 if k else 12.0) for k, (t, top) in enumerate(zip(rows, [658, 748, 758.5, 769, 779.5, 790]))]
    run, _ = match_footer_run(lines)
    assert _texts(run) == rows[1:]


def test_a_neutral_citation_footer_wrapped_inside_its_date_is_matched():
    rows = ["Harbour Land Company Limited v Southern District Council [2025] NZHC 16 [4", "February 2025]"]
    run, _ = match_footer_run([_line(t, 770 + 12 * i) for i, t in enumerate(rows)])
    assert _texts(run) == rows


# -- strip_footer_lines -----------------------------------------------------

def test_the_footer_is_removed_and_other_lines_kept():
    body, footnote = _line("Body text.", 300, size=12.0), _line("1 A footnote.", 740)
    footer = _line("SMITH v JONES [2020] NZSC 92 [30 January 2020]", 770)
    assert strip_footer_lines([body, footnote, footer]) == [body, footnote]


def test_a_wrapped_footer_is_removed_whole():
    rows = ["SMITH AND OTHERS v THE VERY LONG NAMED DEFENDANT LIMITED AND", "ANOTHER [2020] NZSC 92 [30 January 2020]"]
    body = _line("Body text.", 300, size=12.0)
    assert strip_footer_lines([body] + [_line(t, 770 + 11.5 * i) for i, t in enumerate(rows)]) == [body]


def test_a_stray_one_line_footer_higher_on_the_page_is_removed_too():
    stray = _line("SMITH v JONES [2020] NZSC 92 [30 January 2020]", 100)
    other = _line("Ordinary text.", 300, size=12.0)
    assert strip_footer_lines([stray, other]) == [other]


def test_lines_with_no_footer_are_returned_unchanged():
    lines = [_line("One.", 100), _line("Two.", 120)]
    assert strip_footer_lines(lines) == lines


def test_no_lines_give_no_lines():
    assert strip_footer_lines([]) == []


# -- the registry-number footer of the older templates -----------------------------

@pytest.mark.parametrize("text", [
    "SYMONS v WILTSHIRE INVESTMENTS LIMITED SC 92/2011 [16 October 2012]",
    "GUILD V R SC SC CRI 17/2004 [2 February 2005]",
    "SMITH v JONES CA 12/2009 [3 May 2010]",
    "SMITH v JONES CA CRI 12/2009 [3 May 2010]",
])
def test_a_registry_number_footer(text):
    assert REGISTRY_FOOTER.search(text)


@pytest.mark.parametrize("text", [
    "SC 92/2011",
    "SC 92/2011 [16 October 2012] and more",
    "The order in SC 92/2011 was made.",
    "HC 92/2011 [16 October 2012]",
])
def test_a_line_that_is_not_a_registry_number_footer(text):
    assert not REGISTRY_FOOTER.search(text)


# -- match_leading_footer_run ------------------------------------------------

def test_an_empty_page_has_no_leading_footer_run():
    assert match_leading_footer_run([]) is None


def test_a_first_line_that_is_not_a_footer_has_no_leading_run():
    assert match_leading_footer_run([_line("An ordinary quoted line.", 50), _line("Another.", 62)]) is None


def test_a_one_line_footer_at_the_top_is_matched():
    footer = _line("SMITH v JONES [2020] NZSC 92 [30 January 2020]", 50)
    run, text = match_leading_footer_run([footer, _line("Body text.", 300, size=12.0)])
    assert run == [footer]
    assert text == "SMITH v JONES [2020] NZSC 92 [30 January 2020]"


def test_a_footer_wrapped_over_two_lines_at_the_top_is_matched_whole():
    rows = ["SMITH AND OTHERS v THE VERY LONG NAMED DEFENDANT LIMITED AND", "ANOTHER [2020] NZSC 92 [30 January 2020]"]
    run, text = match_leading_footer_run([_line(rows[0], 50), _line(rows[1], 61.5), _line("Body text.", 300, size=12.0)])
    assert _texts(run) == rows
    assert text == " ".join(rows)


def test_a_quoted_line_far_below_the_top_footer_is_not_absorbed():
    footer = _line("SMITH v JONES [2020] NZSC 92 [30 January 2020]", 50)
    run, _ = match_leading_footer_run([footer, _line("A quoted line.", 100)])
    assert run == [footer]


def test_a_line_opening_with_a_footnote_number_just_below_the_top_footer_is_not_absorbed():
    footer = _line("SMITH v JONES [2020] NZSC 92 [30 January 2020]", 50)
    footnote = Line(page=1, elements=[word("1", 113, 65, size=10.0, width=5),
                                      word("Smith v Jones [2015] NZCA 102.", 125, 65, size=10.0, width=150)])
    run, _ = match_leading_footer_run([footer, footnote])
    assert run == [footer]


def test_a_tight_three_line_wrap_at_the_top_is_matched_whole():
    rows = ["SMITH AND OTHERS v THE VERY LONG NAMED", "DEFENDANT LIMITED AND SOME FURTHER PARTIES AND", "ANOTHER [2020] NZSC 92 [30 January 2020]"]
    run, _ = match_leading_footer_run([_line(t, 50 + 10.0 * i) for i, t in enumerate(rows)])
    assert _texts(run) == rows


def test_a_fourth_line_in_mixed_case_ends_the_leading_run():
    rows = ["SMITH AND OTHERS v THE VERY LONG NAMED", "DEFENDANT LIMITED AND SOME FURTHER PARTIES AND",
            "ANOTHER [2020] NZSC 92 [30 January 2020]", "Some mixed case line below."]
    run, _ = match_leading_footer_run([_line(t, 50 + 10.5 * i) for i, t in enumerate(rows)])
    assert _texts(run) == rows[:3]


def test_a_long_footer_in_capitals_at_the_top_runs_to_five_lines():
    rows = ["ALPHA BETA, GAMMA DELTA AND EPSILON ZETA",
            "BEING THE TRUSTEES OF THE ALPHA BETA FAMILY TRUST V THETA",
            "LTD A DULY INCORPORATED COMPANY AND IOTA KAPPA AND LAMBDA",
            "MU NU BEING THE TRUSTEES AND EXECUTORS OF THE ESTATE OF XI",
            "OMICRON  CA CA97/2008  28 JULY 2009"]
    lines = [_line(t, 50 + 10.5 * i) for i, t in enumerate(rows)] + [_line("quoted text", 200, size=12.0)]
    run, _ = match_leading_footer_run(lines)
    assert _texts(run) == rows
