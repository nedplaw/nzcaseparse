"""The closing net: words the parser found or lost that the Markdown has not shown."""
from __future__ import annotations

import ast
import re

from .inline import escape

# Provenance repeats the text of fields shown elsewhere; the other two are not reading text. `reasons` repeats the
# judges and writers shown by `coram` and the printed headings, and its blocks the parser built have no text of
# their own.
NOT_TEXT_FIELDS = frozenset({"provenance", "judgment_type", "unverified", "reasons"})
# Keys inside a field's value whose strings are numbers or repeat text shown beside them.
NOT_TEXT_KEYS = frozenset({"number", "italic_runs", "bold_runs", "start_paragraph", "paragraph",
                           "before_paragraph"})
WORD = re.compile(r"\w+", re.UNICODE)
LOST_TEXT = re.compile(r"""^(?P<quoted>(['"]).*\2) is in no output field$""", re.S)


def _value_strings(value) -> list[str]:
    if isinstance(value, str):
        return [value]
    if isinstance(value, dict):
        # A role the parser filled in (from the counsel lines or a default) is not a word the PDF printed there.
        skip = NOT_TEXT_KEYS | ({"role"} if value.get("role_backfilled") or value.get("role_inferred") else set())
        return [s for k, v in value.items() if k not in skip for s in _value_strings(v)]
    if isinstance(value, (list, tuple)):
        return [s for v in value for s in _value_strings(v)]
    return []


def _words(text: str) -> list[str]:
    return [w.lower() for w in WORD.findall(text)]


def _unshown_fields(metadata: dict, shown: set[str]) -> list[str]:
    provenance = metadata.get("provenance") or {}
    entries = []
    for key, value in metadata.items():
        if key in NOT_TEXT_FIELDS:
            continue
        strings = [s for s in _value_strings(value) if s.strip()]
        if not any(w not in shown for s in strings for w in _words(s)):
            continue
        page = (provenance.get(key) or {}).get("page")
        where = f"Page {page}, " if isinstance(page, int) else ""
        entries.append(f"- {where}field `{key}`: {escape('; '.join(strings))}")
    return entries


def _unquoted(quoted: str) -> str:
    """The text a `repr` string stands for, or what is between the quotes when it is not one."""
    try:
        return ast.literal_eval(quoted)
    except (SyntaxError, ValueError):
        return quoted[1:-1]


def _lost_text(doc: dict) -> list[str]:
    entries = []
    for reason in (doc.get("verification") or {}).get("reasons") or []:
        if reason.get("code") != "text_lost":
            continue
        match = LOST_TEXT.match(reason.get("message", ""))
        text = _unquoted(match.group("quoted")) if match else reason.get("message", "")
        where = f"Page {reason['page']}: " if reason.get("page") else ""
        entries.append(f"- {where}{escape(text)}")
    return entries


def render_unplaced_text(lines: list[str], doc: dict) -> None:
    """Every metadata field with a word that is nowhere in the Markdown so far, and every span
    the text ledger reported lost, each with its page where known. Prints nothing when empty."""
    shown = set(_words("\n".join(lines)))
    entries = _unshown_fields(doc.get("metadata") or {}, shown) + _lost_text(doc)
    if not entries:
        return
    lines.append("---")
    lines.append("")
    lines.append("## Text the parser did not place")
    lines.append("")
    lines.append("*The parser read these words from the PDF but could not put them in the structure above.*")
    lines.append("")
    lines.extend(entries)
    lines.append("")
