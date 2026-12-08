"""The case title: the page-1 footer without its date, else the first party against the second."""
from __future__ import annotations

import re

MONTHS = ("January|February|March|April|May|June|July|August|September|October|November|December")
BRACKETED_DATE_END = re.compile(rf"\s*\[\d{{1,2}}\s+(?:{MONTHS})\s+\d{{4}}\]\s*$")
BARE_DATE_END = re.compile(rf"\s+\d{{1,2}}\s+(?:{MONTHS})\s+\d{{4}}\s*$")

# File-number prefixes that open the tail of a footer ("SC SC 35/2005", "SC CIV 26/2004").
FILE_PREFIXES = frozenset({"SC", "CA", "CIV", "CRI", "CP"})
FILE_NUMBER = re.compile(r"^\d+/\d+")
# A token made only of letters, apostrophes and hyphens: the only kind that is re-cased.
NAME_WORD = re.compile(r"^[^\W\d_](?:[^\W\d_]|['’\-])*$")
LOWER_CASE_WORDS = frozenset({"of", "the", "and", "for", "in", "on", "at", "to", "by"})
# Words of this many letters or fewer are left as printed: "R", "AN", "NZ", "BNZ" are initials.
INITIALS_MAX_LETTERS = 3
# Short words that are words, not initials, and are re-cased: "NEW", "LAW", "ORS" (and others), "LTD".
SHORT_WORDS = frozenset({"new", "law", "ors", "ltd"})
# "MC" and then at least three letters: "MCNEILLY" is "McNeilly".
MC_PREFIX = re.compile(r"^MC(?=[^\W\d_]{3})")


def strip_footer_date(footer: str) -> str:
    """The footer without the date it ends on, bracketed ("[5 April 2005]") or bare ("6 June 2006")."""
    without = BRACKETED_DATE_END.sub("", footer)
    if without == footer:
        without = BARE_DATE_END.sub("", footer)
    return without.strip()


def _tail_start(tokens: list[str]) -> int:
    """Index of the first token of the citation or file number the title ends with."""
    for i, token in enumerate(tokens):
        if token.startswith("["):
            return i
        if token in FILE_PREFIXES:
            rest = tokens[i + 1:]
            while rest and rest[0] in FILE_PREFIXES:
                rest = rest[1:]
            if rest and FILE_NUMBER.match(rest[0]):
                return i
    return len(tokens)


def _capitalise_part(part: str) -> str:
    if MC_PREFIX.match(part):
        return "Mc" + part[2:].capitalize()
    return part.capitalize()


def _capitalise_word(word: str) -> str:
    return re.sub(r"[^'’\-]+", lambda m: _capitalise_part(m.group()), word)


def _is_all_capitals(words: list[str]) -> bool:
    """No word but a lower-case "v" has a lower-case letter in it."""
    return all(w == "v" or not any(c.islower() for c in w) for w in words)


def title_case(title: str) -> str:
    """A title set wholly in capitals, in title case. The citation or file number it ends with, a
    word with a digit, bracket or slash in it, and a word of three letters or fewer stay as
    printed. A title with a lower-case word in it ("And Anor") is left alone."""
    tokens = title.split()
    names = tokens[:_tail_start(tokens)]
    if not _is_all_capitals(names):
        return title
    out = list(tokens)
    for i, word in enumerate(names):
        if word.lower() == "v":
            out[i] = "v"
        elif word.lower() == "re":
            out[i] = "Re"
        elif not NAME_WORD.match(word) or (len(word) <= INITIALS_MAX_LETTERS and word.lower() not in LOWER_CASE_WORDS
                                           and word.lower() not in SHORT_WORDS):
            continue
        elif word.lower() in LOWER_CASE_WORDS and i > 0 and names[i - 1].lower() != "v":
            out[i] = word.lower()
        else:
            out[i] = _capitalise_word(word)
    return " ".join(out)


def _party_names(metadata: dict) -> list[str]:
    parties = metadata.get("parties") or []
    if not parties:
        for block in metadata.get("party_blocks") or []:
            parties = block.get("parties") or []
            if any(p.get("name") for p in parties):
                break
    return [p["name"] for p in parties if p.get("name")]


def case_title(metadata: dict) -> str:
    """The footer without its date. With no footer, the first party against the second (the head of
    a BETWEEN / AND chain), or the one party alone; "Judgment" with neither."""
    footer = metadata.get("footer")
    if footer and strip_footer_date(str(footer)):
        return title_case(strip_footer_date(str(footer)))
    names = _party_names(metadata)
    if names:
        return title_case(" v ".join(names[:2]))
    return "Judgment"
