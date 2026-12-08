from nzcaseparse.metadata.maori_court_front_page import set_maori_court_front_page
from nzcaseparse.metadata.model import Metadata
from tests.factories import make_doc, word

MLC = "In the Māori Land Court of New Zealand"


def _line(text, top, x0=100.0):
    return word(text, x0, top, width=len(text) * 6, page=1)


def _run(elements, court=MLC):
    md = Metadata()
    if court:
        md.set("court", court)
    set_maori_court_front_page(make_doc({1: elements}), md)
    return md


def _value(md, name):
    return md.fields[name].value if name in md.fields else None


def test_district_line_is_the_registry():
    assert _value(_run([_line("Te Waipounamu District", 100.0)]), "registry") == "Te Waipounamu District"


def test_te_reo_label_with_value_and_the_english_label_under_it_make_a_clause():
    md = _run([_line("WĀHANGA Section 289, Te Ture Whenua Māori Act 1993", 100.0), _line("Under", 114.0),
               _line("MŌ TE TAKE Kekerione 31B", 150.0), _line("In the matter of", 164.0)])
    assert _value(md, "intituling_heading") == [
        {"label": "Under", "text": "Section 289, Te Ture Whenua Māori Act 1993"},
        {"label": "In the matter of", "text": "Kekerione 31B"}]


def test_heard_at_text_becomes_the_hearing_place():
    md = _run([_line("Hearing (Heard at Waitangi, Chatham Islands)", 100.0)])
    assert _value(md, "hearing_place") == "(Heard at Waitangi, Chatham Islands)"


def test_nothing_is_set_for_another_court():
    md = _run([_line("Te Waipounamu District", 100.0)], court="IN THE HIGH COURT OF NEW ZEALAND")
    assert list(md.fields) == ["court"]
