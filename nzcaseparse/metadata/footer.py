"""Builds the footer field from the running footer at the foot of page 1, and takes a judgment date from it."""
from __future__ import annotations

import re
from dataclasses import replace

from ..elements import Document
from ..footer_lines import match_footer_run
from ..layout import group_lines
from .model import Metadata

_FOOTER_BAND_TOP = 0.78  # the footer is in the part of the page below this fraction of its height
_TRAILING_BRACKETED_DATE = re.compile(r"\[(\d{1,2}\s+[A-Z][a-z]+\s+\d{4})\]\s*$")


def set_footer(doc: Document, md: Metadata) -> None:
    """Set `footer` to the running footer printed at the foot of page 1, or mark it unverified.

    The footer repeats the case name and citation ("Mahoney v R [2025] NZSC 187 [5 December 2025]"). It is read
    here and left in place; other stages strip it from the text."""
    page = doc.page(1)
    band_top = _FOOTER_BAND_TOP * page.height
    foot_lines = [line for line in group_lines(doc.page_elements(1)) if line.top >= band_top]
    match = match_footer_run(foot_lines)
    if match is None:
        md.set("footer", None)
    else:
        footer_lines, text = match
        md.set("footer", text, footer_lines)


def judgment_date_from_footer(md: Metadata) -> None:
    """Take `judgment_date` from the end of the footer ("... [9 February 2018]") when no label gave one.

    The field is boxed on the footer. A date found this way is no longer unverified."""
    footer = md.fields.get("footer")
    if "judgment_date" in md.fields or footer is None:
        return
    match = _TRAILING_BRACKETED_DATE.search(str(footer.value))
    if match:
        md.fields["judgment_date"] = replace(footer, value=match.group(1))
        if "judgment_date" in md.unverified:
            md.unverified.remove("judgment_date")
