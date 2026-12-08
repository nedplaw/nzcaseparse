"""Reads a party's name out of the text printed around it: the applicant of an application, the role nouns, names fused into one block."""
from __future__ import annotations

import re

from ..layout import Line
from .headings import looks_all_caps

_APPLICATION_BY_ANYWHERE = re.compile(r"(?i:\bapplications?\b).*?(?i:\bby)\s+(?=\S)", re.S)
_NAME_PUNCTUATION = ",.;:()"


def leading_caps_name(text: str) -> str:
    """The all-capitals run a name is printed in, cut where the prose starts.

    A lower-case "and" between two capitalised words stays. Returns `text` unchanged
    if its first word is not capitalised."""
    words = text.split()
    kept: list[str] = []
    for i, word in enumerate(words):
        core = word.strip(_NAME_PUNCTUATION)
        if not any(c.isalpha() for c in core) or looks_all_caps(core):
            kept.append(word)
        elif core == "and" and i + 1 < len(words) and looks_all_caps(words[i + 1].strip(_NAME_PUNCTUATION)):
            kept.append(word)
        else:
            break
    return " ".join(kept).rstrip(",;:") if kept else text


def applicant_name(text: str) -> str:
    """The applicant from "<NAME> for <relief>": cut at "for", then at the end of the capitals run."""
    return leading_caps_name(re.split(r"\s+for\s+", text, maxsplit=1, flags=re.I)[0])


def application_by_name(text: str) -> str | None:
    """The capitalised name after "application ... by", or None when the clause names nobody.

    An article after "by" stays, as printed ("the COMMISSIONER OF POLICE")."""
    match = _APPLICATION_BY_ANYWHERE.search(text)
    if not match:
        return None
    words = text[match.end():].split()
    article = words[0] if words and words[0].lower() == "the" else ""
    if article:
        words = words[1:]
    first = words[0].strip(_NAME_PUNCTUATION) if words else ""
    if not first or not looks_all_caps(first):
        return None
    name = applicant_name(" ".join(words))
    return f"{article} {name}" if article else name


def singular_role_noun(raw: str) -> str:
    """"Appellants" gives "Appellant"; "Interested Parties" gives "Interested Party"; a singular noun is unchanged."""
    noun = raw.strip()
    lower = noun.lower()
    if lower.startswith("interested part"):
        return "Interested Party"
    if lower.startswith("third part"):
        return "Third Party"
    return noun[:-1] if lower.endswith("s") else noun


def split_fused_name_group(group: list[Line], expected_count: int) -> list[str] | None:
    """The group's text split at commas and whole-word "and" into exactly `expected_count` names.

    Returns None rather than a partial split when the count does not match."""
    text = " ".join(line.text for line in group)
    segments = [s.strip() for s in re.split(r"\s*,\s*|\s+and\s+", text, flags=re.I) if s.strip()]
    return segments if len(segments) == expected_count else None


def party_key(entry: dict) -> tuple[str, str]:
    """A party's name and role with case, punctuation and spacing removed, for comparing parties."""
    def normalise(text: str) -> str:
        return re.sub(r"[\W_]+", "", text).lower()
    return normalise(entry["name"]), normalise(entry["role"])
