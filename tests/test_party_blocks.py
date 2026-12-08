from nzcaseparse.layout import Line
from nzcaseparse.metadata.model import Metadata
from nzcaseparse.metadata.parties import parse_parties
from nzcaseparse.metadata.party_blocks import set_party_blocks, split_party_blocks
from tests.factories import word

KEYWORD_X = 181.0
NAME_X = 250.0
FILE_X = 113.0


def _lines(*rows, pitch=14.0):
    """Lines from rows: a text (at the name column), a (text, x0) pair or a (text, x0, page) triple. A row on a
    new page starts at the top of it."""
    lines, top, current_page = [], 100.0, 1
    for row in rows:
        text, x0, page = (row, NAME_X, 1) if isinstance(row, str) else (row if len(row) == 3 else (*row, 1))
        if page != current_page:
            current_page, top = page, 60.0
        lines.append(Line(page=page, elements=[word(text, x0, top, width=len(text) * 6, page=page)]))
        top += pitch
    return lines


def _kw(text):
    return (text, KEYWORD_X)


def _file(text):
    return (text, FILE_X)


def _blocks(*rows):
    lines = _lines(*rows)
    return split_party_blocks(lines, parse_parties(lines)), lines


def _entries(*rows):
    lines = _lines(*rows)
    md = Metadata()
    set_party_blocks(md, lines, parse_parties(lines))
    return md


ONE_BLOCK = (_file("SC 12/2020"), _kw("BETWEEN ALPHA LIMITED"), "Appellant", _kw("AND BETA LIMITED"), "Respondent")
TWO_BLOCKS = (
    _file("SC 12/2020"), _kw("BETWEEN ALPHA LIMITED"), "Appellant", _kw("AND BETA LIMITED"), "Respondent",
    _file("SC 13/2020"), _kw("BETWEEN GAMMA LIMITED"), "Appellant", _kw("AND DELTA LIMITED"), "Respondent",
)


# -- splitting into blocks ------------------------------------------------------

def test_one_between_block_is_one_block_with_the_numbers_printed_above_it():
    blocks, _ = _blocks(*ONE_BLOCK)
    assert len(blocks) == 1
    assert blocks[0].file_numbers == ["SC 12/2020"]
    assert [(p["name"], p["role"]) for p in blocks[0].parties] == [("ALPHA LIMITED", "Appellant"), ("BETA LIMITED", "Respondent")]


def test_the_block_holds_the_lines_its_parties_were_read_from():
    blocks, lines = _blocks(*ONE_BLOCK)
    assert [line.text for line in blocks[0].lines] == ["ALPHA LIMITED", "Appellant", "BETA LIMITED", "Respondent"]


def test_the_block_names_the_line_each_file_number_was_printed_on():
    blocks, lines = _blocks(*ONE_BLOCK)
    assert blocks[0].file_lines == [lines[0]]


def test_numbers_printed_below_the_block_are_not_its_own():
    blocks, _ = _blocks(*ONE_BLOCK, _file("SC 99/2020"))
    assert blocks[0].file_numbers == ["SC 12/2020"]


def test_with_no_parties_there_are_no_blocks():
    blocks, _ = _blocks(_file("SC 12/2020"), "Some heading")
    assert blocks == []


def test_a_re_block_with_no_role_has_no_parties_and_so_no_block():
    blocks, _ = _blocks(_kw("Re ALPHA LIMITED"))
    assert blocks == []


def test_parties_with_no_between_line_are_one_block_with_no_file_numbers():
    blocks, _ = _blocks(_file("SC 12/2020"), _kw("Re ALPHA LIMITED"), "Applicant")
    assert len(blocks) == 1 and blocks[0].file_numbers == []


def test_two_between_lines_make_two_blocks_each_with_its_own_number():
    blocks, _ = _blocks(*TWO_BLOCKS)
    assert [b.file_numbers for b in blocks] == [["SC 12/2020"], ["SC 13/2020"]]
    assert [[p["name"] for p in b.parties] for b in blocks] == [["ALPHA LIMITED", "BETA LIMITED"], ["GAMMA LIMITED", "DELTA LIMITED"]]


def test_each_block_has_its_own_lines_and_file_lines():
    blocks, lines = _blocks(*TWO_BLOCKS)
    assert [line.text for line in blocks[1].lines] == ["GAMMA LIMITED", "Appellant", "DELTA LIMITED", "Respondent"]
    assert blocks[0].file_lines == [lines[0]] and blocks[1].file_lines == [lines[5]]


def test_and_between_starts_a_block_but_a_plain_and_does_not():
    rows = list(TWO_BLOCKS)
    rows[6] = _kw("AND BETWEEN GAMMA LIMITED")
    blocks, _ = _blocks(*rows)
    assert len(blocks) == 2
    blocks, _ = _blocks(*ONE_BLOCK)
    assert len(blocks) == 1


def test_a_number_inside_the_first_blocks_party_name_is_not_the_second_blocks_number():
    blocks, _ = _blocks(
        _file("SC 12/2020"), _kw("BETWEEN M (SC 99/2020)"), "Appellant", _kw("AND BETA LIMITED"), "Respondent",
        _file("SC 13/2020"), _kw("BETWEEN GAMMA LIMITED"), "Appellant")
    assert blocks[1].file_numbers == ["SC 13/2020"]
    assert len(blocks[1].file_lines) == 1


def test_a_number_repeated_above_a_block_is_listed_once_with_the_first_line():
    blocks, lines = _blocks(_file("SC 12/2020"), _file("SC 12/2020"), _kw("BETWEEN ALPHA LIMITED"), "Appellant")
    assert blocks[0].file_numbers == ["SC 12/2020"] and blocks[0].file_lines == [lines[0]]


def test_two_numbers_above_one_block_are_both_its_own():
    blocks, _ = _blocks(_file("SC 12/2020"), _file("SC 13/2020"), _kw("BETWEEN ALPHA LIMITED"), "Appellant")
    assert blocks[0].file_numbers == ["SC 12/2020", "SC 13/2020"]


def test_a_second_block_with_no_parties_is_left_out():
    blocks, _ = _blocks(*ONE_BLOCK, _file("SC 13/2020"), _kw("BETWEEN"))
    assert len(blocks) == 1 and blocks[0].file_numbers == ["SC 12/2020"]


def test_a_block_with_no_role_line_ends_at_the_next_between_so_the_next_block_gets_no_numbers():
    blocks, _ = _blocks(
        _file("SC 12/2020"), _kw("BETWEEN ALPHA LIMITED"), _file("SC 13/2020"), _kw("BETWEEN GAMMA LIMITED"), "Appellant")
    assert [(b.file_numbers, [p["name"] for p in b.parties]) for b in blocks] == [([], ["GAMMA LIMITED"])]


def test_a_number_on_the_between_line_itself_is_not_the_blocks_number():
    blocks, _ = _blocks(_file("SC 12/2020"), _kw("BETWEEN M (SC 99/2020)"), "Appellant")
    assert blocks[0].file_numbers == ["SC 12/2020"]


def test_a_number_in_a_later_partys_name_is_not_the_next_blocks_number():
    blocks, _ = _blocks(
        _file("SC 12/2020"), _kw("BETWEEN ALPHA LIMITED"), "Appellant", _kw("AND M (SC 99/2020)"), "Respondent",
        _file("SC 13/2020"), _kw("BETWEEN GAMMA LIMITED"), "Appellant")
    assert blocks[1].file_numbers == ["SC 13/2020"]


def test_a_number_on_the_last_role_line_is_not_the_next_blocks_number():
    blocks, _ = _blocks(
        _file("SC 12/2020"), _kw("BETWEEN ALPHA LIMITED"), "Appellant", _kw("AND BETA LIMITED"), "Respondent in SC 99/2020",
        _kw("BETWEEN GAMMA LIMITED"), "Appellant")
    assert blocks[1].file_numbers == []


def test_two_numbers_on_one_line_are_both_taken():
    blocks, _ = _blocks(_file("SC 12 & 13/2020"), _kw("BETWEEN ALPHA LIMITED"), "Appellant")
    assert blocks[0].file_numbers == ["SC 12/2020", "SC 13/2020"]


# -- the field --------------------------------------------------------------------

def test_with_no_blocks_the_field_is_unverified():
    md = _entries(_file("SC 12/2020"), "Some heading")
    assert "party_blocks" not in md.fields and md.unverified == ["party_blocks"]


def test_an_entry_has_the_numbers_parties_page_and_rounded_box():
    md = _entries(*ONE_BLOCK)
    (entry,) = md.fields["party_blocks"].value
    assert entry["file_number"] == ["SC 12/2020"]
    assert [p["name"] for p in entry["parties"]] == ["ALPHA LIMITED", "BETA LIMITED"]
    lines = _lines(*ONE_BLOCK)
    party_lines = lines[1:]
    assert entry["page"] == 1
    assert entry["bbox"] == tuple(round(v, 2) for v in (
        min(l.bbox[0] for l in party_lines), min(l.bbox[1] for l in party_lines),
        max(l.bbox[2] for l in party_lines), max(l.bbox[3] for l in party_lines)))
    assert "boxes" not in entry


def test_the_file_number_has_its_own_box_apart_from_the_party_lines():
    md = _entries(*ONE_BLOCK)
    (entry,) = md.fields["party_blocks"].value
    number_line = _lines(*ONE_BLOCK)[0]
    assert entry["file_number_bbox"] == tuple(round(v, 2) for v in number_line.bbox)
    assert "file_number_boxes" not in entry


def test_a_block_with_no_file_number_has_no_file_number_box():
    entry = _entries(_kw("Re ALPHA LIMITED"), "Applicant").fields["party_blocks"].value[0]
    assert "file_number_bbox" not in entry and entry["file_number"] == []


def test_a_block_over_a_page_break_has_one_box_per_page():
    md = _entries(_file("SC 12/2020"), _kw("BETWEEN ALPHA LIMITED"), "Appellant", _kw("AND BETA LIMITED", ), ("Respondent", NAME_X, 2))
    (entry,) = md.fields["party_blocks"].value
    assert entry["page"] == 1
    assert [box["page"] for box in entry["boxes"]] == [1, 2]
    assert entry["bbox"] == entry["boxes"][0]["bbox"]


def test_file_numbers_on_two_pages_have_a_box_each():
    md = _entries(_file("SC 12/2020"), (_file("SC 13/2020")[0], FILE_X, 2), _kw("BETWEEN ALPHA LIMITED", ), "Appellant")
    entry = md.fields["party_blocks"].value[0]
    assert entry["file_number"] == ["SC 12/2020", "SC 13/2020"]
    assert [box["page"] for box in entry["file_number_boxes"]] == [1, 2]
    assert entry["file_number_bbox"] == entry["file_number_boxes"][0]["bbox"]


def test_the_fields_own_box_is_over_all_the_blocks_party_lines():
    md = _entries(*TWO_BLOCKS)
    lines = _lines(*TWO_BLOCKS)
    party_lines = lines[1:5] + lines[6:]
    field = md.fields["party_blocks"]
    assert len(field.value) == 2
    assert field.bbox[1] == min(l.bbox[1] for l in party_lines) and field.bbox[3] == max(l.bbox[3] for l in party_lines)


def test_each_entry_is_in_printed_order():
    md = _entries(*TWO_BLOCKS)
    assert [e["file_number"] for e in md.fields["party_blocks"].value] == [["SC 12/2020"], ["SC 13/2020"]]


def test_boxes_are_rounded_to_two_places():
    rows = [("SC 12/2020", 113.12345), ("BETWEEN ALPHA LIMITED", 181.12345), ("Appellant", 250.12345)]
    lines = [Line(page=1, elements=[word(text, x0, 100.45678 + 14 * i, width=77.77777, page=1)])
             for i, (text, x0) in enumerate(rows)]
    md = Metadata()
    set_party_blocks(md, lines, parse_parties(lines))
    entry = md.fields["party_blocks"].value[0]
    for key in ("bbox", "file_number_bbox"):
        assert all(round(v, 2) == v for v in entry[key]) and any(round(v, 1) != v for v in entry[key])
    assert isinstance(entry["bbox"], tuple)
