"""The order banner, one lettered order to a paragraph."""
from __future__ import annotations

import re

from .inline import apply_inline_markup

# "A. The Court ..." (a lone capital, a full stop, a capitalised word), and "A The Court ..."
# (a lone capital straight after the previous order's closing full stop).
ORDER_LETTER_WITH_PERIOD = re.compile(r"(?<!\A)\b([A-Z])\.\s+(?=[A-Z])")
ORDER_LETTER_BARE = re.compile(r"(?<=\.)\s+([A-Z])\s+(?=[A-Z][a-z])")


def order_banner_breaks(text: str) -> list[int]:
    breaks = {m.start(1) for m in ORDER_LETTER_WITH_PERIOD.finditer(text)}
    breaks |= {m.start(1) for m in ORDER_LETTER_BARE.finditer(text)}
    return sorted(breaks)


def render_order_banner(lines: list[str], metadata: dict) -> None:
    """Each lettered order on its own line. Runs are applied with the whole banner's offsets, so
    one that crosses a break lands in both pieces."""
    text = metadata["order_banner"]
    provenance = (metadata.get("provenance") or {}).get("order_banner") or {}
    italic_runs = provenance.get("italic_runs") or []
    bold_runs = provenance.get("bold_runs") or []
    bounds = [0, *order_banner_breaks(text), len(text)]
    for start, end in zip(bounds, bounds[1:]):
        lines.append(apply_inline_markup(text[start:end], start, italic_runs, [], bold_runs))
        lines.append("")
