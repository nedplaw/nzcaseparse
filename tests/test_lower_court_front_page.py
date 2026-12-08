from nzcaseparse.metadata.lower_court_front_page import set_lower_court_front_page
from nzcaseparse.metadata.model import Metadata
from tests.factories import make_doc, word

DC = "IN THE DISTRICT COURT AT AUCKLAND"


def _line(text, top, x0=100.0):
    return word(text, x0, top, width=len(text) * 6, page=1)


def _run(elements, court=DC):
    md = Metadata()
    if court:
        md.set("court", court)
    set_lower_court_front_page(make_doc({1: elements}), md)
    return md


def _value(md, name):
    return md.fields[name].value if name in md.fields else None


def test_place_lines_become_the_registry_and_its_te_reo_twin():
    md = _run([_line("AT MANUKAU", 100.0), _line("KI MANUKAU", 120.0)])
    assert _value(md, "registry") == "AT MANUKAU"
    assert _value(md, "registry_reo") == "KI MANUKAU"


def test_te_reo_place_with_a_macron_is_read():
    assert _value(_run([_line("KI TĀMAKI MAKAURAU", 100.0)]), "registry_reo") == "KI TĀMAKI MAKAURAU"


def test_in_the_matter_clause_is_kept_as_an_intituling_heading():
    md = _run([_line("IN THE MATTER OF", 100.0), _line("THE CARE OF CHILDREN ACT 2004", 120.0, x0=160.0)])
    assert _value(md, "intituling_heading")[0]["label"] == "IN THE MATTER OF"


def test_the_editorial_note_takes_its_wrapped_second_line():
    md = _run([_line("EDITORIAL NOTE: CHANGES MADE TO THIS JUDGMENT APPEAR IN", 100.0),
               _line("[SQUARE BRACKETS].", 112.0)])
    assert _value(md, "editorial_note") == "EDITORIAL NOTE: CHANGES MADE TO THIS JUDGMENT APPEAR IN [SQUARE BRACKETS]."


def test_nothing_is_set_for_a_senior_court():
    for court in ("IN THE HIGH COURT OF NEW ZEALAND", "IN THE COURT OF APPEAL OF NEW ZEALAND",
                  "IN THE SUPREME COURT OF NEW ZEALAND"):
        assert list(_run([_line("AT AUCKLAND", 100.0)], court=court).fields) == ["court"]


def test_nothing_is_set_with_no_court():
    assert _run([_line("AT AUCKLAND", 100.0)], court=None).fields == {}


def test_the_employment_courts_english_place_is_not_left_as_the_te_reo_court():
    md = Metadata()
    md.set("court", "IN THE EMPLOYMENT COURT OF NEW ZEALAND")
    place = _line("AUCKLAND", 100.0)
    md.set("court_reo", "AUCKLAND", [place])
    set_lower_court_front_page(make_doc({1: [place, _line("I TE KŌTI TAKE MAHI O AOTEAROA", 120.0),
                                             _line("TĀMAKI MAKAURAU", 132.0)]}), md)
    assert _value(md, "court_reo") == "I TE KŌTI TAKE MAHI O AOTEAROA"
    assert _value(md, "registry") == "AUCKLAND"
    assert _value(md, "registry_reo") == "TĀMAKI MAKAURAU"
