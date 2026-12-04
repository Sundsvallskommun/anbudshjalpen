"""How LOU sections are referred to, linked and quoted, shared by the API, the engines and MCP."""

from __future__ import annotations

import re
from collections.abc import Iterator

LOU_HTML_URL = "https://data.riksdagen.se/dokument/sfs-2016-1145.html"
EXCERPT_CHARS = 400
_SENTENCE_END = re.compile(r"(?<=[.!?])\s+(?=[A-ZÅÄÖ])")
_CHAPTER_REFERENCE = re.compile(
    r"(?<![\w.])(?P<chapter>\d{1,2})\s*(?P<letter>[a-z])?\s*kap\.?"
    r"\s*(?P<section>\d{1,3})\s*(?P<suffix>[a-z])?\s*§",
    re.IGNORECASE,
)
_COLON_REFERENCE = re.compile(
    r"^\s*(?:lou\s+)?(?P<chapter>\d{1,2})\s*:\s*(?P<section>\d{1,3})\s*(?P<suffix>[a-z])?\s*$",
    re.IGNORECASE,
)
_CHAPTER = re.compile(r"\s*(\d+)\s*([a-z])?\s*(?:kap\.?)?\s*", re.IGNORECASE)
_SECTION = re.compile(r"\s*(\d{1,3})\s*([a-z])?\s*§?\s*", re.IGNORECASE)


def _number_key(number: str, suffix: str | None) -> str:
    """The stored spelling of a chapter or section, e.g. '19 a' for '19A'."""

    return f"{int(number)} {suffix.lower()}" if suffix else str(int(number))


def parse_lou_section(chapter: str | int, section: str) -> tuple[str, str] | None:
    """Normalise separate chapter and section inputs for lookup in our copy of the law."""

    chapter_match = _CHAPTER.fullmatch(str(chapter))
    section_match = _SECTION.fullmatch(section)
    if chapter_match is None or section_match is None:
        return None
    return _number_key(chapter_match[1], chapter_match[2]), _number_key(section_match[1], section_match[2])


def lou_references_in(text: str) -> Iterator[tuple[str, str]]:
    """Every chapter and section written in running text, in reading order."""

    for match in _CHAPTER_REFERENCE.finditer(text):
        yield _number_key(match["chapter"], match["letter"]), _number_key(match["section"], match["suffix"])


def parse_lou_reference(ref: str) -> tuple[str, str] | None:
    """The first written reference, or a standalone shorthand such as 'LOU 4:2a'."""

    first = next(lou_references_in(ref), None)
    if first is not None:
        return first
    match = _COLON_REFERENCE.fullmatch(ref)
    if match is None:
        return None
    return _number_key(match["chapter"], None), _number_key(match["section"], match["suffix"])


def lou_reference(chapter: str | int, section: str) -> str:
    """Human-readable reference, e.g. "LOU 19 a kap. 2 §"."""

    return f"LOU {chapter} kap. {section} §"


def lou_url(chapter: str | int, section: str) -> str:
    """Link to the section in Riksdagen's HTML edition.

    Its anchors are K{chapter}P{section} without spaces, e.g. K19aP3a for 19 a kap. 3 a §
    (checked against the HTML on 2026-10-05).
    """

    return f"{LOU_HTML_URL}#K{str(chapter).replace(' ', '')}P{section.replace(' ', '')}"


def lou_excerpt(text: str, limit: int = EXCERPT_CHARS) -> str:
    """The start of a section's text, cut after a whole sentence, with " …" when shortened.

    A reader can trust a whole sentence of law; half of one can say the opposite. Only a
    first sentence longer than `limit` is cut at a word. "13 kap. 1 §" is no sentence end,
    since a new sentence starts with a capital letter.
    """

    collapsed = " ".join(text.split())
    if len(collapsed) <= limit:
        return collapsed
    kept = ""
    for sentence in _SENTENCE_END.split(collapsed):
        longer = f"{kept} {sentence}".strip()
        if len(longer) > limit:
            break
        kept = longer
    if not kept:
        cut = collapsed.rfind(" ", 0, limit)
        kept = collapsed[: cut if cut > 0 else limit].rstrip(" ,;:")
    return f"{kept} …"
