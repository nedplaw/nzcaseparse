"""The judge's sign-off under the last paragraph, taken out of where paragraph tagging left it."""
from __future__ import annotations

import re

from .calibrate import Thresholds
from .elements import Document
from .layout import Line
from .paragraphs.paragraph_text import rebuild_geometry
from .paragraphs.quotes import detect_quotes
from .paragraphs.records import Paragraph

# A judge's name with its suffix: "Hinton J", "A B Smith CJ", "Associate Judge Van Der Berg".
_NAME = (r"(?:Associate Judge\s+[A-Z][\w'’ -]+"
         r"|(?:[A-Z]\.?\s)*[A-Z][\w'’-]+(?:\s[A-Z][\w'’-]+)*\s(?:J|JJ|CJ|P|AJ|ACJ))")
_SIGN_OFF = re.compile(rf"{_NAME}$")
_RULE = re.compile(r"_{5,}$")
_RULE_AND_NAME = re.compile(rf"_{{5,}}\s*({_NAME})$")
_BOX_TOLERANCE = 1.0  # points; an element whose centre is this near a heading's box belongs to the heading


def split_judge_sign_off(
    paragraphs: list[Paragraph], headings: list[dict], doc: Document, thresholds: Thresholds,
) -> tuple[str, list[Line]] | None:
    """Remove the sign-off from the last paragraph or the headings, in place, and return its name and printed
    lines; None when there is none (or the last paragraph is the synthetic one)."""
    if not paragraphs or paragraphs[-1].synthetic:
        return None
    found = _from_last_paragraph(paragraphs[-1], thresholds)
    return found or _from_trailing_heading(paragraphs[-1], headings, doc)


def _from_last_paragraph(paragraph: Paragraph, thresholds: Thresholds) -> tuple[str, list[Line]] | None:
    """A rule and name taken off the end of the paragraph's members, which are then rebuilt."""
    members = paragraph.members
    if len(members) < 2:
        return None
    last = members[-1].text
    match = _RULE_AND_NAME.match(last)
    if match:
        taken, name = members[-1:], match.group(1)
    elif _SIGN_OFF.match(last) and _RULE.match(members[-2].text) and len(members) > 2:
        taken, name = members[-2:], last
    else:
        return None
    paragraph.members = members[:-len(taken)]
    rebuild_geometry(paragraph)
    paragraph.quotes = detect_quotes(paragraph.members, thresholds)
    return name, [Line(page=member.page, elements=list(member.elements)) for member in taken if member.elements]


def _from_trailing_heading(
    paragraph: Paragraph, headings: list[dict], doc: Document,
) -> tuple[str, list[Line]] | None:
    """A name that paragraph tagging read as a heading after the last paragraph, removed from `headings`. Its lines
    are the page's spans inside the heading's box."""
    if not paragraph.boxes:
        return None
    end = max((box["page"], box["bbox"][1]) for box in paragraph.boxes)
    for heading in reversed(headings):
        if heading["before_paragraph"] is not None or (heading["page"], heading["bbox"][1]) <= end:
            break
        if _SIGN_OFF.match(heading["text"]):
            headings.remove(heading)
            left, top, right, bottom = heading["bbox"]
            elements = [
                element for element in doc.page_elements(heading["page"])
                if left - _BOX_TOLERANCE <= (element.bbox[0] + element.bbox[2]) / 2 <= right + _BOX_TOLERANCE
                and top - _BOX_TOLERANCE <= (element.bbox[1] + element.bbox[3]) / 2 <= bottom + _BOX_TOLERANCE]
            return heading["text"], [Line(page=heading["page"], elements=elements)] if elements else []
    return None
