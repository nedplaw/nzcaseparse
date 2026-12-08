"""The `reasons` field: every block of separate reasons in a judgment, with its judges, writer, header box, first
paragraph and its own slice of the table of contents."""
from __future__ import annotations

from ..elements import Document
from ..layout import Line
from ..patterns import PARA_MARKER
from .model import Metadata
from .reasons_scan import HeaderBlock, reasons_page_lines, scan_reasons_headers


def set_reasons(doc: Document, md: Metadata) -> None:
    """Set `reasons`, a list of blocks sorted by first paragraph. A judgment whose first block starts past
    paragraph 1 (or has no header at all) gets a synthetic leading block built from `coram` and `given_by`."""
    pages = reasons_page_lines(doc)
    blocks = [_block_dict(header, _start_paragraph(pages, header)) for header in scan_reasons_headers(doc, md, pages)]
    if blocks:
        blocks = _sorted(_without_repeated_headers(blocks, md))
    if not blocks or blocks[0]["start_paragraph"] not in (None, "1"):
        blocks.insert(0, _leading_block(md))
    _add_table_of_contents(blocks, md)
    md.set("reasons", blocks, None)


def _start_paragraph(pages: dict[int, list[Line]], header: HeaderBlock) -> str | None:
    """The number of the first "[n]" paragraph at or after the header, searching on over the block's own table of
    contents page(s)."""
    for number in range(header.search_page, max(pages) + 1):
        begin = header.search_index + 1 if number == header.search_page else 0
        for line in pages.get(number, [])[begin:]:
            marker = PARA_MARKER.match(line.text)
            if marker:
                return str(int(marker.group(1)))
    return None


def _block_dict(header: HeaderBlock, start_paragraph: str | None) -> dict:
    block = {
        "heading": header.heading,
        "judges": header.judges,
        "given_by": header.given_by,
        "given_by_page": header.given_by_page,
        "given_by_bbox": header.given_by_bbox,
        "page": header.page,
        "bbox": header.bbox,
        "synthetic": False,
    }
    if header.annotation:
        block["annotation"] = header.annotation
    block["start_paragraph"] = start_paragraph
    return block


def _sorted(blocks: list[dict]) -> list[dict]:
    """Blocks by first paragraph, those with none last."""
    return sorted(blocks, key=lambda block: (block["start_paragraph"] is None, int(block["start_paragraph"] or 0)))


def _without_repeated_headers(blocks: list[dict], md: Metadata) -> list[dict]:
    """Two blocks cannot share a first paragraph. With a panel (`coram`), a bare heading echoing the whole panel
    loses to the named block beside it, unless every block in the group echoes the panel. With no panel, blocks
    alike in start, judges and writer are one block and the last of them stays."""
    blocks = _sorted(blocks)
    coram = md.fields["coram"].value if "coram" in md.fields else None
    if not coram:
        return list({(b["start_paragraph"], tuple(b["judges"]), tuple(b["given_by"])): b for b in blocks}.values())
    by_start: dict[str | None, list[dict]] = {}
    for block in blocks:
        by_start.setdefault(block["start_paragraph"], []).append(block)
    kept: list[dict] = []
    for group in by_start.values():
        named = [block for block in group if block["judges"] != coram]
        kept.extend(named if len(group) > 1 and named else group)
    return kept


def _leading_block(md: Metadata) -> dict:
    """A block for paragraph 1 built from the fields already read, marked synthetic: it has no header of its own."""
    coram = md.fields["coram"].value if "coram" in md.fields else None
    given_by = md.fields["given_by"].value if "given_by" in md.fields else None
    return {
        "heading": None,
        "judges": coram or ([given_by] if given_by else []),
        "given_by": [given_by] if given_by else (coram or []),
        "given_by_page": None,
        "given_by_bbox": None,
        "page": None,
        "bbox": None,
        "start_paragraph": "1",
        "synthetic": True,
    }


def _add_table_of_contents(blocks: list[dict], md: Metadata) -> None:
    """Each block's own `table_of_contents`: the document-wide entries whose paragraph lies in its range."""
    entries = md.fields["table_of_contents"].value if "table_of_contents" in md.fields else None
    for index, block in enumerate(blocks):
        following = blocks[index + 1]["start_paragraph"] if index + 1 < len(blocks) else None
        block["table_of_contents"] = _entries_in_range(
            entries, _as_int(block["start_paragraph"]), _as_int(following)) if entries else []


def _as_int(paragraph: str | None) -> int | None:
    return int(paragraph) if paragraph is not None else None


def _entries_in_range(entries: list[dict], start: int | None, end: int | None) -> list[dict]:
    """The entries whose paragraph is at least `start` and below `end`; one with no numeric paragraph is left out."""
    kept = []
    for entry in entries:
        try:
            number = int(entry["paragraph"])
        except (KeyError, ValueError, TypeError):
            continue
        if (start is None or number >= start) and (end is None or number < end):
            kept.append(entry)
    return kept
