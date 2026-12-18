"""Cuts one sentence of a job description into the separate things it asks for.

"Python, FastAPI and Docker" is three requirements. Kept as one, a single weak skill
would decide about all of them. Only positions are returned, so every item still
quotes the original text. Plain rules, no AI.
"""

import re
from collections.abc import Sequence

from app.services.skill_matching import find_skill_spans

# "Required skills:" introduces a list, and is not part of its first item.
_LABEL = re.compile(r"^\W*(?:[^\s:,]+\s+){0,3}[^\s:,]+\s*:\s*(?=\S)")
_SEPARATOR = re.compile(
    r"\s*[,;]\s*(?:(?P<listed>and|or)\b\s*)?|\s+(?P<joined>and|or)\s+|\s*&\s*", re.I
)
# Everything after one of these belongs together.
_CHOICE = re.compile(r"\b(?:one|any|at least one) of\b|\beither\b", re.I)
_IN_BRACKETS = re.compile(r"\([^()]*\)")
# A tool that is not in the catalog, such as "Excel" or "AWS". In lower case it is
# more likely to belong to the words before it: "Python, decorators and typing".
_LIKE_A_NAME = re.compile(r"[A-Z0-9]\S*(?:\s+\S+){0,3}\W*$")
_REQUIRED = re.compile(r"\b(?:must|required|mandatory|compulsory|essential)\b", re.I)
_PREFERRED = re.compile(
    r"\b(?:a plus|an advantage|preferred|nice to have|good to have|bonus|optional)\b", re.I
)

Names = Sequence[tuple[str, int]]


def split_items(text: str, names: Names) -> list[tuple[int, int]]:
    """Return the start and end of each item. One item means: do not cut.

    When it is not clear where an item ends, the text stays together. Readiness
    judges each skill of an item separately, so that is never too generous.
    """
    whole = [(0, len(text))]
    skills = find_skill_spans(text, names)
    if not skills:
        return whole
    # The "and" in "HTTP and REST APIs" and the commas in brackets separate nothing.
    hidden = [(start, end) for start, end, _ in skills]
    hidden += [match.span() for match in _IN_BRACKETS.finditer(text)]
    readable = text
    for start, end in hidden:
        readable = readable[:start] + "x" * (end - start) + readable[end:]

    label = _LABEL.match(readable)
    begin = label.end() if label else 0
    choice = _CHOICE.search(readable, begin)
    limit = choice.end() if choice else len(text)

    items = [(begin, len(text))]
    # Where the items began that "A, B, or C" would join again.
    since_and = 0
    seen = {skill for start, _, skill in skills if start < _first_cut(readable, begin)}
    cuts = [cut for cut in _SEPARATOR.finditer(readable, begin) if cut.end() <= limit]
    for number, cut in enumerate(cuts):
        next_cut = cuts[number + 1].start() if number + 1 < len(cuts) else len(text)
        word = (cut["listed"] or cut["joined"] or "").lower()
        if word == "or":
            if cut["listed"]:
                items[since_and:] = [(items[since_and][0], len(text))]
            seen |= {s for start, _, s in skills if cut.end() <= start < next_cut}
            continue
        named = {s for start, _, s in skills if cut.end() <= start < next_cut}
        part = text[cut.end() : next_cut]
        if not (named - seen or (not named and _LIKE_A_NAME.match(part))):
            continue
        seen |= named
        items[-1] = (items[-1][0], cut.start())
        items.append((cut.end(), len(text)))
        if word == "and":
            since_and = len(items) - 1
    if len(items) == 1:
        return whole
    return [_trim(text, start, end) for start, end in items]


def _first_cut(text: str, begin: int) -> int:
    cut = _SEPARATOR.search(text, begin)
    return cut.start() if cut else len(text)


def _trim(text: str, start: int, end: int) -> tuple[int, int]:
    part = text[start:end]
    start += len(part) - len(part.lstrip())
    return start, start + len(part.strip().rstrip(".;,").rstrip())


def is_choice(text: str, names: Names) -> bool:
    """Say whether one of the named skills is enough, as in "Django or FastAPI"."""
    skills = find_skill_spans(text, names)
    if len({skill for _, _, skill in skills}) < 2:
        return False
    choice = _CHOICE.search(text)
    if choice and choice.start() < skills[0][0]:
        return True
    between = [
        text[left[1] : right[0]].lower() for left, right in zip(skills, skills[1:])
    ]
    has_list = any(re.search(r",\s*or\b", gap) for gap in between)
    return all(
        re.search(r"\bor\b", gap) or (has_list and gap.strip() == ",") for gap in between
    )


def item_importance(text: str, importance: str) -> str:
    """Return what the item itself says, or else the importance of its sentence."""
    if _PREFERRED.search(text):
        return "preferred"
    return "required" if _REQUIRED.search(text) else importance
