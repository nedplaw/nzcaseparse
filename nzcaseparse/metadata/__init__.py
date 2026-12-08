"""The front matter of a judgment: court, citation, parties, judges, counsel and dates."""
from __future__ import annotations

from ..calibrate import Thresholds, calibrate
from ..elements import Document
from .court_issued import parse_court_issued
from .footer import judgment_date_from_footer, set_footer
from .front_matter import front_matter_lines
from .front_page_note import set_front_page_note
from .hc_front_page import set_hc_front_page
from .judgment_heading import set_judgment_heading
from .lower_court_front_page import set_lower_court_front_page
from .maori_court_front_page import set_maori_court_front_page
from .model import Metadata
from .order_banner import set_order_banner
from .reasons import set_reasons
from .reasons_index import set_reasons_index
from .summary_of_reasons_heading import set_summary_of_reasons_heading
from .suppression_banner import set_suppression_banner
from .table_of_contents import set_table_of_contents


def parse_metadata(doc: Document, thresholds: Thresholds | None = None) -> Metadata:
    """Read a court-issued judgment's metadata: the front-matter fields, then the passes that read the page itself.

    `thresholds` are the document's calibrated sizes; with none given they are calibrated from `doc`."""
    md = parse_court_issued(front_matter_lines(doc))
    set_judgment_heading(doc, md)
    set_order_banner(doc, md)
    set_suppression_banner(doc, md)
    set_footer(doc, md)
    judgment_date_from_footer(md)
    set_front_page_note(doc, md)
    set_table_of_contents(doc, md, thresholds or calibrate(doc))
    set_reasons_index(doc, md)
    set_summary_of_reasons_heading(doc, md)
    set_reasons(doc, md)
    set_hc_front_page(doc, md)
    set_lower_court_front_page(doc, md)
    set_maori_court_front_page(doc, md)
    return md
