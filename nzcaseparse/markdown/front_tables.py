"""The front page's tables: court and citation block, party tables, Hearing/Coram/Counsel/Judgment."""
from __future__ import annotations

import re

from .inline import escape

PAPERS_WORDS = re.compile(r"\(?(?:(?:determined|dealt with) )?on (?:the )?papers\)?(?: at [A-ZĀ-Ū][\wĀ-ſ]+)?", re.I)


def join_values(values) -> str:
    return "; ".join(str(v) for v in values) if values else ""


def bench(names) -> str:
    """The judges as the PDF prints them: commas, then "and" before the last ("A CJ, B, C and D JJ")."""
    names = [str(name) for name in names or [] if name]
    return ", ".join(names[:-1]) + " and " + names[-1] if len(names) > 1 else "".join(names)


def lines_table(values: list[str]) -> list[str]:
    """Lines that must stay visually distinct, as a one-column table with a row each."""
    return ["| |", "|---|", *(f"| {v} |" for v in values)]


def render_intituling(lines: list[str], metadata: dict) -> None:
    """Court names, then file numbers and citation. A consolidated appeal shows only its first
    block's file number here; later blocks print theirs above their own party table."""
    left = [t for t in (metadata.get("court"), metadata.get("court_reo"), metadata.get("registry"),
                        metadata.get("registry_reo")) if t]
    if left:
        lines.extend(lines_table(left))
        lines.append("")

    file_numbers = metadata.get("file_number") or []
    party_blocks = metadata.get("party_blocks") or []
    if party_blocks:
        file_numbers = party_blocks[0].get("file_number") or file_numbers
    right = list(file_numbers)
    if metadata.get("neutral_citation"):
        right.append(metadata["neutral_citation"])
    if right:
        lines.extend(lines_table(right))
        lines.append("")


def _printed_role(party: dict) -> str:
    """The role the party block printed under the name; none when the parser filled it in from the counsel lines
    or a default."""
    return "" if party.get("role_backfilled") or party.get("role_inferred") else party.get("role") or ""


def render_parties(lines: list[str], metadata: dict) -> None:
    """One table per party block, BETWEEN then AND. A block with fewer than two parties has
    nothing to tabulate (the title already names it)."""
    blocks = metadata.get("party_blocks") or (
        [{"parties": metadata["parties"]}] if metadata.get("parties") else []
    )
    for i, block in enumerate(blocks):
        parties = block.get("parties") or []
        if len(parties) < 2:
            continue
        if i > 0:
            file_numbers = block.get("file_number") or []
            if file_numbers:
                lines.extend(lines_table(file_numbers))
                lines.append("")
        if len(parties) == 2 and all(p.get("connector") == "v" for p in parties):
            lines.extend(lines_table([escape(parties[0].get("name", "")), "v", escape(parties[1].get("name", ""))]))
            lines.append("")
            continue
        has_role = any(_printed_role(p) for p in parties)
        lines.append("| | Party | Role |" if has_role else "| | Party |")
        lines.append("|---|---|---|" if has_role else "|---|---|")
        for j, party in enumerate(parties):
            keyword = "**BETWEEN**" if j == 0 else "**AND**"
            row = f"| {keyword} | {escape(party.get('name', ''))} |"
            lines.append(row + (f" {escape(_printed_role(party))} |" if has_role else ""))
        lines.append("")


def _labelled_rows(metadata: dict) -> list[tuple[tuple[int, float], str, str]]:
    provenance = metadata.get("provenance") or {}
    printed = metadata.get("labels") or {}
    rows: list[tuple[tuple[int, float], str, str]] = []

    def add(field: str, label: str, value, default_top: float) -> None:
        if not value:
            return
        entry = provenance.get(field) or {}
        bbox = entry.get("bbox") or [0.0, default_top]
        rows.append(((entry.get("page", 0), bbox[1]), escape(printed.get(field) or label), escape(str(value))))

    add("hearing_date", "Hearing", metadata.get("hearing_date"), 0.0)
    add("coram", "Coram", bench(metadata.get("coram")), 1.0)
    add("counsel", "Counsel", join_values(metadata.get("counsel")), 2.0)
    judgment = " at ".join(str(v) for v in (metadata.get("judgment_date"), metadata.get("judgment_time")) if v)
    papers, under_hearing = _papers_note(metadata)
    if papers and under_hearing:
        add("hearing_date", "Hearing", papers, 0.0)
    elif papers:
        judgment = f"{papers} {judgment}".strip()
    add("judgment_date", "Judgment", judgment, 3.0)

    for entry in metadata.get("other_labels") or []:
        if entry.get("label") and entry.get("value"):
            bbox = entry.get("bbox") or [0.0, 4.0]
            rows.append(((entry.get("page", 0), bbox[1]), escape(entry["label"]), escape(str(entry["value"]))))
    return rows


def _papers_note(metadata: dict) -> tuple[str, bool]:
    """The words saying the judgment was decided on the papers, as printed, and whether they stood under the
    hearing label. ("", False) when it was not, or the words are not to be found."""
    if not metadata.get("on_the_papers"):
        return "", False
    raw = ((metadata.get("provenance") or {}).get("on_the_papers") or {}).get("raw") or ""
    match = PAPERS_WORDS.search(raw)
    if not match:
        return "", False
    return match.group(0), raw.lower().startswith("hearing") and not metadata.get("hearing_date")


def render_labels(lines: list[str], metadata: dict) -> None:
    """The label block as a two-column table in printed order: provenance position for the four
    standard labels, the entry's own box for the rest, a fixed order when there are no boxes. Each
    label is as printed (`labels`), with the usual name only where none was printed."""
    rows = _labelled_rows(metadata)
    if not rows:
        return
    rows.sort(key=lambda row: row[0])
    lines.append("| | |")
    lines.append("|---|---|")
    for _, label, value in rows:
        lines.append(f"| **{label}:** | {value} |")
    lines.append("")
