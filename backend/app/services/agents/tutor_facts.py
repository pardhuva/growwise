"""Finds exact details in an answer that nothing Growwise has can confirm.

A small model invents ports, limits and settings with the same confidence as true
ones. Plain rules cannot say which are wrong, so the student is told to check them.
"""

import re

MAX_DETAILS = 6
# What to check in the documentation: commands, settings, names in code, and numbers.
_DETAILS = re.compile(
    r"`[^`\n]{1,60}`"
    # git rebase, docker exec. Written small, so that "Docker is" does not count.
    r"|\b(?:git|docker|npm|npx|pip|python|kubectl|curl|redis-cli|psql|mvn|java|node) "
    r"(?!(?:is|are|has|can|will|and|or|to|the|a|in|on|with|uses?|does|code)\b)[a-z][\w-]*"
    r"|(?<!\w)--?[a-z][\w-]*"
    r"|(?<!\w)@[A-Za-z]\w*"
    r"|(?<![\w/])/[\w{}.-]+(?:/[\w{}.-]+)+"
    r"|\b\w+(?:[._]\w+)+(?:\(\))?"
    r"|\b[a-z]+[A-Z]\w*(?:\(\))?"
    # Not the "4" of "4xx", which is a class of status codes.
    r"|\b\d(?!xx\b)[\d.,:/]*\d?\s?(?:%|[KMGT]i?B\b|bytes?\b|ms\b|seconds?\b|minutes?\b|hours?\b"
    r"|days?\b|weeks?\b|bits?\b)?"
)
# "e.g." and "Node.js" only look like code.
_NOT_DETAILS = re.compile(r"e\.g|i\.e|[A-Z]\w+\.js")
_LIST_NUMBER = re.compile(r"(?:^|\s)\d{1,2}[.)]\s(?=\S)")
# A question for a value that somebody has to look up.
ASKS_FOR_EXACT_VALUE = re.compile(
    r"\b(how (many|much|long|large|big|often)|by default|default|maximum|minimum|"
    r"(which|what) (is the )?(port|version|size|limit|number|value|flag|setting|address|"
    r"subnet|command|option))\b",
    re.I,
)


def _plain(text: str) -> str:
    return re.sub(r"\s+", " ", text.replace("`", "")).lower()


def find_unconfirmed(answer: str, known: str) -> list[str]:
    """List the exact details of an answer that are not in the known text."""
    known = _plain(known)
    found: dict[str, None] = {}
    for match in _DETAILS.finditer(_LIST_NUMBER.sub(" ", answer)):
        detail = match.group().strip(" .,:;`")
        # Code such as `...` has nothing left here, and one letter is not worth checking.
        too_short = len(detail) < 2 and not detail.isdigit()
        if too_short or _NOT_DETAILS.fullmatch(detail):
            continue
        plain = re.escape(_plain(detail).removesuffix("()"))
        # "80" must not be confirmed by "8080" or "1.80".
        before = r"[\w.]" if detail[0].isdigit() else r"\w"
        if not re.search(rf"(?<!{before}){plain}(?!\w)", known):
            found.setdefault(detail)
    return list(found)[:MAX_DETAILS]
