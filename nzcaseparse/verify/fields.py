"""Required metadata per court, and checks that the front page agrees with itself."""
from __future__ import annotations

import json
import re
from datetime import date
from importlib.resources import files

from .model import CheckResult, Reason
from .tiers import parse_judgment_date

REQUIRED_FIELDS: dict[str, tuple[str, ...]] = {
    "NZSC": ("court", "file_number", "neutral_citation", "parties", "coram", "judgment_date"),
    "NZCA": ("court", "file_number", "neutral_citation", "parties", "coram", "judgment_date", "counsel"),
    "NZHC": ("court", "registry", "file_number", "neutral_citation", "parties", "judgment_date", "counsel", "given_by"),
}
CITATION_FIRST_SEEN = {"NZSC": date(2005, 2, 17), "NZCA": date(2007, 2, 16), "NZHC": date(2012, 1, 1)}
NEUTRAL_CITATION = re.compile(r"\[\d{4}\]\s*NZ(?:SC|CA|HC)\s*\d+")
FOOTER_CITATION_AND_DATE = re.compile(r"\[(\d{4})\]\s*NZ(?:SC|CA|HC)\s*\d+\s*\[\d{1,2}\s+\w+\s+(\d{4})\]")
ROLE_ONLY = re.compile(
    r"^(?:(?:First|Second|Third|Fourth|Fifth|Sixth|Seventh|Eighth|Ninth|Tenth)\s+)?"
    r"(?:Appellants?|Respondents?|Applicants?|Plaintiffs?|Defendants?|Interveners?)$", re.I)
APOSTROPHE_VARIANTS = re.compile("[‘’ʼ`]")
JUDGE_SUFFIX = re.compile(r"\b(CJ|JJ|J)\b")
MIN_SURNAME_LENGTH = 3


def normalise_whitespace(text) -> str:
    return re.sub(r"\s+", " ", str(text or "")).strip()


def known_exceptions() -> dict:
    """Per neutral citation, the required fields the printed judgment really does not carry, with the evidence."""
    return json.loads(files("nzcaseparse").joinpath("data/known_exceptions.json").read_text(encoding="utf-8"))


def judge_tokens(name_or_list) -> set[str]:
    """Bare lower-case surnames of a coram entry list or a `given_by` string, for a loose membership test.

    Words under three letters are dropped, which cuts the suffixes (J, JJ, CJ), and every apostrophe glyph
    becomes one, so "Kós JJ" and "Kós" agree and O'Regan matches however it is printed."""
    if name_or_list is None:
        return set()
    text = name_or_list if isinstance(name_or_list, str) else " ".join(name_or_list)
    text = APOSTROPHE_VARIANTS.sub("'", text)
    text = text.replace(" and ", " ").replace(",", " ")
    return {word.lower() for word in text.split() if len(word) >= MIN_SURNAME_LENGTH}


def writing_judge_in_panel(coram, given_by) -> bool | None:
    """Whether every name in `given_by` is on the panel; None when it cannot be checked.

    Not checkable: no coram, no `given_by`, or no surname in it. "the Court" is trivially the whole panel."""
    if not coram or not given_by:
        return None
    if "the court" in given_by.lower():
        return True
    writer_tokens = judge_tokens(given_by)
    if not writer_tokens:
        return None
    return writer_tokens.issubset(judge_tokens(coram))


def check_required_fields(result: dict, court: str | None) -> CheckResult:
    """Fail once for each field the court's list requires that is missing or unverified.

    A court with no list (None) checks nothing."""
    metadata = result["metadata"]
    unverified = set(metadata.get("unverified") or [])
    excused = known_exceptions().get(normalise_whitespace(metadata.get("neutral_citation")), {})
    reasons = [Reason("missing_field", f"required field {field!r} was not found")
               for field in REQUIRED_FIELDS.get(court, ())
               if _is_missing(field, metadata, unverified, excused, court)]
    return CheckResult("required_fields", not reasons, reasons)


def _is_missing(field: str, metadata: dict, unverified: set, excused: dict, court: str) -> bool:
    if field not in unverified and metadata.get(field):
        return False
    if field == "coram" and metadata.get("judgment_type") == "individual":
        return False
    if field == "counsel" and metadata.get("on_the_papers"):
        return False  # no hearing, so no appearances; a counsel line printed but not parsed is the ledger's to catch
    if field in excused:
        return False
    return not (field == "neutral_citation" and _before_citations(metadata, court))


def _before_citations(metadata: dict, court: str) -> bool:
    first, when = CITATION_FIRST_SEEN.get(court), parse_judgment_date(metadata)
    return bool(first and when and when < first)


def check_internal_consistency(result: dict) -> CheckResult:
    """Fail when the front page contradicts itself or its own footer, or a field reads like a misparse."""
    metadata = result["metadata"]
    reasons = _writer_reasons(metadata)
    citation_conflict = _footer_citation_conflict(result)
    reasons += citation_conflict
    if not citation_conflict:
        reasons += _footer_year_conflict(metadata.get("footer"))
    reasons += _suspect_solicitors(metadata.get("solicitors") or [])
    reasons += _role_named_parties(metadata.get("parties") or [])
    return CheckResult("internal_consistency", not reasons, reasons)


def _writer_reasons(metadata: dict) -> list[Reason]:
    coram, given_by = metadata.get("coram"), metadata.get("given_by")
    if writing_judge_in_panel(coram, given_by) is False:
        return [Reason("writer_not_in_panel", f"{given_by!r} is not in the panel {coram!r}")]
    return []


def _footer_citation_conflict(result: dict) -> list[Reason]:
    """The footer prints a neutral citation that differs from the front page's. A footer with only a
    file number has nothing to compare."""
    metadata = result["metadata"]
    footer = metadata.get("footer")
    if not isinstance(footer, str):
        return []
    citation, footer_text = normalise_whitespace(metadata.get("neutral_citation")), normalise_whitespace(footer)
    if citation in footer_text:
        return []
    printed = NEUTRAL_CITATION.search(footer_text)
    if not printed:
        return []
    return [Reason("source_citation_conflict",
                   f"the judgment prints two different citations: {citation!r} on the front page, "
                   f"{printed.group(0)!r} in the running footer"
                   + _which_is_wrong(result.get("source", ""), citation, printed.group(0)))]


def _which_is_wrong(source: str, front: str, footer: str) -> str:
    """Name the misprint when the file name settles it: judgments are filed under their neutral citation."""
    match = re.match(r"(\d{4})-([A-Z]+)-(\d+)", source)
    if not match:
        return ""
    filed = f"[{match.group(1)}] {match.group(2)} {match.group(3)}"
    if filed == front:
        return f"; the file name agrees with the front page, so the running footer is wrong (it prints {footer!r})"
    if filed == footer:
        return "; the file name agrees with the footer, so the front page is wrong"
    return ""


def _footer_year_conflict(footer) -> list[Reason]:
    """A neutral citation is issued in the year of release, so a citation year before the footer's own
    date year is a misprint. A footer dated before the citation year is not (an effective date)."""
    if not isinstance(footer, str):
        return []
    both = FOOTER_CITATION_AND_DATE.search(footer)
    if both and int(both.group(1)) < int(both.group(2)):
        return [Reason("citation_year_conflict",
                       f"the footer cites [{both.group(1)}] but is dated {both.group(2)}: {both.group(0)!r}")]
    return []


def _suspect_solicitors(listed: list[dict]) -> list[Reason]:
    """An entry with no city and no "for", among entries where others have one, is the tail of a wrapped
    party name, a stray mark or a file reference, not a firm."""
    reasons = []
    for record in listed:
        firm = str(record.get("firm or name") or "")
        if record.get("for") is None and "," not in firm and any(r.get("for") for r in listed):
            reasons.append(Reason("solicitor_record_suspect", f"solicitor entry {firm!r} has neither a city nor a party"))
    return reasons


def _role_named_parties(parties: list[dict]) -> list[Reason]:
    reasons = []
    for party in parties:
        name = str(party.get("name") or "").strip()
        if ROLE_ONLY.match(name):
            reasons.append(Reason("party_name_is_a_role", f"a party is named {name!r}, which is a role, not a name"))
    return reasons
