"""Fixture builders for the Markdown tests: hand-built dicts shaped like `parse_pdf` output."""


# ── fixture helpers ──────────────────────────────────────────────────────

def _doc(**overrides):
    base = {
        "source": "test.pdf",
        "metadata": {},
        "paragraphs": [],
        "headings": [],
        "footnote_markers": [],
        "footnotes": [],
        "warnings": [],
    }
    base.update(overrides)
    return base


def _para(number, text, marker_ids=None, quotes=None, italic_runs=None, bold_runs=None):
    out = {
        "number": number,
        "pages": [1],
        "boxes": [],
        "text": text,
        "marker_ids": marker_ids or [],
        "quotes": quotes or [],
    }
    if italic_runs:
        out["italic_runs"] = italic_runs
    if bold_runs:
        out["bold_runs"] = bold_runs
    return out


def _marker(id, number, char_offset, page=1):
    return {
        "id": id, "number": number, "page": page,
        "marker_bbox": (0, 0, 1, 1), "anchor_bbox": (0, 0, 1, 1),
        "anchor_text": None, "paragraph": None, "char_offset": char_offset,
    }


def _footnote(number, text, italic_runs=None, referenced_by=None, bold_runs=None):
    out = {
        "number": number, "page": 1, "bbox": (0, 0, 1, 1), "line_boxes": [],
        "text": text, "spans_pages": [], "referenced_by": referenced_by or [],
        "boxes": [],
    }
    if italic_runs:
        out["italic_runs"] = italic_runs
    if bold_runs:
        out["bold_runs"] = bold_runs
    return out


def _heading(text, before_paragraph, italic_runs=None, bold_runs=None):
    out = {"text": text, "page": 1, "bbox": (0, 0, 1, 1), "before_paragraph": before_paragraph}
    if italic_runs is not None:
        out["italic_runs"] = italic_runs
    if bold_runs is not None:
        out["bold_runs"] = bold_runs
    return out


def _runs(text, *phrases):
    """`italic_runs`/`bold_runs`-shaped entries, one per phrase, located by
    `text.index` -- hand-written expectations elsewhere in this file stay
    literal; this only saves counting offsets in the fixtures."""
    out = []
    for phrase in phrases:
        start = text.index(phrase)
        out.append({"start": start, "end": start + len(phrase), "text": phrase, "boxes": []})
    return out


def _footnoted_doc():
    text1, text2 = "First rule.", "Second rule, see Smith."
    return _doc(
        paragraphs=[_para("1", text1, marker_ids=["m1"]), _para("2", text2, marker_ids=["m2", "m3"])],
        footnote_markers=[_marker("m1", 1, len(text1)), _marker("m2", 2, 11), _marker("m3", 3, len(text2))],
        footnotes=[
            _footnote(1, "Ibid.", referenced_by=["m1"]),
            _footnote(2, "Case B.", referenced_by=["m2"]),
            _footnote(3, "Case C.", referenced_by=["m3"]),
        ],
        metadata={"footer": "Nation v Nation [2005] NZSC 14",
                  "solicitors": [{"firm or name": "Crown Law", "for": "Respondent"}]},
    )


# ── order banner: lettered items on their own lines ─────────────────────

def _order_doc(banner: str):
    """order_banner is entirely bold on the real page (README's own note,
    confirmed 2024-NZSC-1) -- a full-length bold run reproduces that,
    since bold/italic are never invented by the split itself, only
    (correctly) placed per resulting span."""
    return _doc(metadata={
        "order_banner": banner,
        "provenance": {"order_banner": {"bold_runs": [{"start": 0, "end": len(banner)}]}},
    })
