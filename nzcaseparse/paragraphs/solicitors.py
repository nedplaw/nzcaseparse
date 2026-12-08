"""Split a "Solicitors:" trailer that ended up fused onto the end of a body-size paragraph back out of it."""
from __future__ import annotations

import re

from ..patterns import SOLICITORS_LABEL
from ..solicitor_trailer import COPY_TO, TRAILER_STOP, group_wrapped_lines, solicitor_record
from .records import MemberLine, Paragraph

# "Solicitors for Mrs X: Firm (City)." (the colon comes after the party). Plural only: a singular one matched a
# quoted email ("the solicitor for Dysart as follows:") and cut the paragraph there.
_SOLICITORS_FOR = re.compile(r"^\s*Solicitors\s+for\s+(.+?)\s*:\s*(.*)$", re.I)
# A label anywhere in a line. The capitalised singular "Solicitor:" only (prose says "the solicitor: ..."), and a
# colon-less label only as a whole line.
_SOLICITORS_ANYWHERE = re.compile(
    r"Solicitors\s*:|(?-i:Solicitor)\s*:|Solicitors\s+for\s+.+?:|^\s*(?-i:Solicitors?)\s*$", re.I)
_GAP_RATIO = 1.8  # a gap over this many line heights ends a run of firm lines


def split_paragraph_solicitors(paragraph: Paragraph, page_width: float = 0.0) -> list[dict]:
    """Remove a solicitors block from the end of `paragraph.members`, in place, and return its records; nothing is
    removed and [] is returned when no label is found. The caller rebuilds the paragraph's text and boxes."""
    found = _find_label(paragraph.members)
    if found is None:
        return []
    index, label_start = found
    kept, removed = _cut_at_label(paragraph.members, index, label_start)
    removed = removed[:_block_end(removed)]
    paragraph.members[:] = kept
    return _records_from_members(removed, page_width)


def _find_label(members: list[MemberLine]) -> tuple[int, int] | None:
    """The first member holding a label, and where in its text the label starts. A label counts when it opens the
    line or is capitalised: mid-sentence lower case it is prose that introduces a quoted letter."""
    for index, member in enumerate(members):
        match = _SOLICITORS_ANYWHERE.search(member.text)
        if match and (match.start() == 0 or member.text[match.start()].isupper()):
            return index, match.start()
    return None


def _cut_at_label(members: list[MemberLine], index: int, label_start: int) -> tuple[list[MemberLine], list[MemberLine]]:
    """Split the members into those kept and those removed. A label opening its line removes that member and all
    after it. A label in the middle of a line cuts that member's text there: the tail becomes a member of its own, and
    neither half keeps spans, since they no longer match the text."""
    if label_start == 0:
        return members[:index], members[index:]
    member = members[index]
    tail = MemberLine(page=member.page, text=member.text[label_start:].strip(), bbox=member.bbox,
                      char_start=member.char_start, size=member.size)
    member.text = member.text[:label_start].rstrip()
    member.elements = []
    return members[:index + 1], [tail] + members[index + 1:]


def _block_end(removed: list[MemberLine]) -> int:
    """The index in `removed` where the run of firm lines ends: the first line on the same page as the one before it
    and more than `_GAP_RATIO` line heights below it, else `len(removed)`. What follows (an appendix heading and its
    table) is not a firm. A page break is never the boundary: its gap is not comparable to a line pitch."""
    for index in range(1, len(removed)):
        previous, current = removed[index - 1], removed[index]
        if current.page != previous.page:
            continue
        pitch = previous.bbox[3] - previous.bbox[1]
        if pitch > 0 and current.bbox[1] - previous.bbox[3] > pitch * _GAP_RATIO:
            return index
    return len(removed)


def _records_from_members(removed: list[MemberLine], page_width: float) -> list[dict]:
    """Solicitor records from the removed members, in one of three shapes: "Solicitors for <party>: <firm>" on one
    line, a "Solicitors:" label over bare "<firm> for <party>" lines, or a "Copy to:" label over recipients. Any other
    line (a "Reported by:" trailer) is dropped with no record."""
    records: list[dict] = []
    index = 0
    while index < len(removed):
        text = removed[index].text
        party_match = _SOLICITORS_FOR.match(text)
        if party_match:
            records.append({"firm or name": party_match.group(2).strip().rstrip(".").strip(),
                            "for": party_match.group(1).strip() or None,
                            "_page": removed[index].page, "_boxes": [removed[index].bbox]})
            index += 1
        elif SOLICITORS_LABEL.match(text):
            index = _read_solicitors_block(removed, index, records, page_width)
        elif COPY_TO.match(text):
            index = _read_copy_block(removed, index, records, page_width)
        else:
            index += 1
    return records


def _read_solicitors_block(removed: list[MemberLine], index: int, records: list[dict], page_width: float) -> int:
    """Read a "Solicitors:" label and the firm lines under it into `records`; the index after them. The block ends at
    another label, or at a "Counsel:", "To:" or "Copy ..." label, which closes the firms and drops what follows."""
    label = removed[index]
    inline = SOLICITORS_LABEL.match(label.text).group(1).strip()
    index += 1
    if inline:
        records.append(solicitor_record(inline, [label]))
    firm_lines: list[MemberLine] = []
    while index < len(removed):
        text = removed[index].text.strip()
        if SOLICITORS_LABEL.match(text) or COPY_TO.match(text) or _SOLICITORS_FOR.match(text):
            break
        if TRAILER_STOP.match(text):
            index = len(removed)
            break
        firm_lines.append(removed[index])
        index += 1
    records.extend(_records_from_firm_lines(firm_lines, page_width))
    return index


def _read_copy_block(removed: list[MemberLine], index: int, records: list[dict], page_width: float) -> int:
    """Read a "Copy to:" label and the recipient lines under it into `records`, each of kind `copy_to`; the index
    after them. The block ends at a "Solicitors:" or another "Copy to:" label."""
    inline = COPY_TO.match(removed[index].text).group(1).strip()
    recipients = [removed[index]]
    index += 1
    while index < len(removed) and not (SOLICITORS_LABEL.match(removed[index].text.strip())
                                        or COPY_TO.match(removed[index].text.strip())):
        recipients.append(removed[index])
        index += 1
    if inline:
        recipients[0] = MemberLine(page=recipients[0].page, text=inline, bbox=recipients[0].bbox, char_start=0)
    else:
        recipients = recipients[1:]
    for record in _records_from_firm_lines(recipients, page_width):
        record["kind"] = "copy_to"
        records.append(record)
    return index


def _records_from_firm_lines(members: list[MemberLine], page_width: float) -> list[dict]:
    """One record per firm. With the page width known, a line that wraps is joined to its tail; without it every
    printed line is a record."""
    if page_width <= 0:
        return [solicitor_record(member.text.strip(), [member]) for member in members]
    return [solicitor_record(" ".join(member.text.strip() for member in group), group)
            for group in group_wrapped_lines(members, page_width)]
