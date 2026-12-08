from __future__ import annotations

from datetime import date

from nzcaseparse.verify.model import CheckResult
from nzcaseparse.verify.tiers import court_code, decide_status, is_measured, load_ranges, parse_judgment_date, tier_for

RANGES = [
    {"court": "NZSC", "from": "2020-01-01", "to": "2025-12-31", "tier": "supported"},
    {"court": "NZSC", "from": "2005-01-01", "to": None, "tier": "experimental"},
    {"court": "NZHC", "from": "2012-01-01", "tier": "experimental"},
]


def test_court_from_citation_then_court_line():
    assert court_code({"neutral_citation": "[2016] NZCA 18"}) == "NZCA"
    assert court_code({"court": "IN THE HIGH COURT OF NEW ZEALAND AUCKLAND REGISTRY"}) == "NZHC"
    assert court_code({"court": "IN THE SUPREME COURT OF NEW ZEALAND"}) == "NZSC"
    assert court_code({"court": "IN THE COURT OF APPEAL OF NEW ZEALAND"}) == "NZCA"


def test_court_line_is_read_in_any_case():
    assert court_code({"court": "In the Court of Appeal"}) == "NZCA"


def test_citation_wins_over_the_court_line():
    assert court_code({"neutral_citation": "[2016] NZCA 18", "court": "IN THE HIGH COURT"}) == "NZCA"


def test_citation_with_no_space_still_reads():
    assert court_code({"neutral_citation": "[2016]NZSC18"}) == "NZSC"


def test_citation_of_another_court_falls_back_to_the_court_line():
    assert court_code({"neutral_citation": "[2016] NZDC 18", "court": "IN THE SUPREME COURT"}) == "NZSC"


def test_high_court_citation_reads_without_the_court_line():
    assert court_code({"neutral_citation": "[2019] NZHC 2585", "court": "IN THE SUPREME COURT"}) == "NZHC"


def test_citation_with_no_number_is_not_a_citation():
    assert court_code({"neutral_citation": "[2016] NZCA", "court": "IN THE HIGH COURT"}) == "NZHC"


def test_other_courts_and_no_court_give_none():
    assert court_code({"court": "IN THE EMPLOYMENT COURT"}) is None
    assert court_code({}) is None
    assert court_code({"neutral_citation": None, "court": None}) is None


def test_judgment_date_parsed_from_label_value():
    assert parse_judgment_date({"judgment_date": "18 February 2016 at 3.00 pm"}) == date(2016, 2, 18)
    assert parse_judgment_date({"judgment_date": "1st May 2024"}) == date(2024, 5, 1)
    assert parse_judgment_date({"judgment_date": None}) is None
    assert parse_judgment_date({}) is None


def test_every_month_reads_to_its_number():
    months = ["January", "February", "March", "April", "May", "June", "July", "August", "September",
              "October", "November", "December"]
    for number, month in enumerate(months, start=1):
        assert parse_judgment_date({"judgment_date": f"2 {month} 2020"}) == date(2020, number, 2)


def test_month_is_read_in_any_case_and_ordinals_are_dropped():
    assert parse_judgment_date({"judgment_date": "22ND SEPTEMBER 2020"}) == date(2020, 9, 22)
    assert parse_judgment_date({"judgment_date": "3rd march 2020"}) == date(2020, 3, 3)
    assert parse_judgment_date({"judgment_date": "4th July 2020"}) == date(2020, 7, 4)


def test_impossible_date_is_none():
    assert parse_judgment_date({"judgment_date": "31 February 2020"}) is None


def test_text_that_is_not_a_date_is_none():
    assert parse_judgment_date({"judgment_date": "On the papers"}) is None
    assert parse_judgment_date({"judgment_date": "May 2024"}) is None
    assert parse_judgment_date({"judgment_date": "1 Mayor 2024"}) is None


def test_a_day_with_extra_digits_in_front_is_not_a_date():
    assert parse_judgment_date({"judgment_date": "112 February 2020"}) is None


def test_the_first_date_in_the_value_is_taken():
    assert parse_judgment_date({"judgment_date": "5 June 2020, reissued 7 July 2020"}) == date(2020, 6, 5)


def test_first_matching_range_wins():
    assert tier_for("NZSC", date(2024, 1, 30), RANGES) == ("supported", None)
    assert tier_for("NZSC", date(2010, 1, 1), RANGES) == ("experimental", None)


def test_range_ends_are_inside_the_range():
    assert tier_for("NZSC", date(2020, 1, 1), RANGES) == ("supported", None)
    assert tier_for("NZSC", date(2025, 12, 31), RANGES) == ("supported", None)
    assert tier_for("NZSC", date(2026, 1, 1), RANGES) == ("experimental", None)
    assert tier_for("NZSC", date(2019, 12, 31), RANGES) == ("experimental", None)
    assert tier_for("NZSC", date(2005, 1, 1), RANGES) == ("experimental", None)


def test_a_range_with_no_end_is_open():
    assert tier_for("NZHC", date(2099, 1, 1), RANGES) == ("experimental", None)


def test_only_the_courts_own_ranges_count():
    assert tier_for("NZHC", date(2024, 1, 1), RANGES) == ("experimental", None)
    assert tier_for("NZCA", date(2024, 1, 1), RANGES) == ("unsupported", "court_not_recognised")


def test_new_judgment_after_corpus_keeps_the_open_range_tier():
    assert tier_for("NZSC", date(2099, 10, 1), load_ranges()) == ("supported", None)
    assert tier_for("NZHC", date(2099, 10, 1), load_ranges()) == ("experimental", None)


def test_out_of_range_and_unknown_court_are_unsupported():
    assert tier_for("NZSC", date(2004, 6, 1), RANGES) == ("unsupported", "date_out_of_range")
    assert tier_for(None, date(2024, 1, 1), RANGES) == ("unsupported", "court_not_recognised")
    assert tier_for(None, None, RANGES) == ("unsupported", "court_not_recognised")


def test_missing_date_is_experimental_and_left_to_required_fields():
    assert tier_for("NZSC", None, RANGES) == ("experimental", None)


def test_packaged_ranges_mark_the_appellate_courts_supported():
    ranges = load_ranges()
    assert {r["court"]: r["tier"] for r in ranges} == {"NZSC": "supported", "NZCA": "supported", "NZHC": "experimental"}
    assert tier_for("NZCA", date(2003, 1, 1), ranges) == ("supported", None)
    assert tier_for("NZCA", date(2002, 12, 31), ranges) == ("unsupported", "date_out_of_range")
    assert tier_for("NZHC", date(2012, 1, 1), ranges) == ("experimental", None)
    assert tier_for("NZHC", date(2011, 12, 31), ranges) == ("unsupported", "date_out_of_range")
    assert tier_for("NZSC", date(2005, 1, 1), ranges) == ("supported", None)
    assert tier_for("NZSC", date(2004, 12, 31), ranges) == ("unsupported", "date_out_of_range")


def test_every_packaged_range_says_why():
    assert all(r["basis"] for r in load_ranges())


def test_a_range_is_measured_once_it_has_a_sample():
    ranges = [{"court": "NZSC", "from": "2005-01-01", "tier": "supported", "sample_size": 50},
              {"court": "NZCA", "from": "2003-01-01", "tier": "supported", "sample_size": 0}]
    assert is_measured("NZSC", date(2024, 1, 1), ranges)
    assert not is_measured("NZCA", date(2024, 1, 1), ranges)
    assert not is_measured("NZSC", date(2004, 1, 1), ranges)
    assert not is_measured("NZSC", None, ranges)
    assert not is_measured(None, date(2024, 1, 1), ranges)


def test_status():
    ok, bad = CheckResult("a", True), CheckResult("b", False)
    assert decide_status("supported", [ok], measured=True) == "verified"
    assert decide_status("supported", [ok], measured=False) == "checks_passed"
    assert decide_status("experimental", [ok], measured=True) == "checks_passed"
    assert decide_status("unmeasured", [ok], measured=False) == "checks_passed"
    assert decide_status("supported", [ok, bad], measured=True) == "flagged"
    assert decide_status("experimental", [bad], measured=False) == "flagged"
    assert decide_status("supported", [], measured=True) == "verified"
