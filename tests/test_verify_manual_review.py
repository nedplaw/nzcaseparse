from __future__ import annotations

from nzcaseparse.verify.manual_review import manual_review


def test_a_listed_judgment_gives_its_reason():
    assert "by hand" in manual_review("2015-NZSC-42.pdf")


def test_an_unlisted_judgment_gives_none():
    assert manual_review("2015-NZSC-41.pdf") is None


def test_a_file_name_that_carries_no_citation_gives_none():
    assert manual_review("judgment (1).pdf") is None
    assert manual_review("") is None


def test_the_citation_is_read_from_the_start_of_the_name():
    assert manual_review("x2015-NZSC-42.pdf") is None
    assert manual_review("2015-NZSC-42-extra.pdf") is not None
