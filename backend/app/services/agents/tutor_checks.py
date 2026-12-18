"""Checks what the tutor wrote, before a student sees it. Plain rules, no model.

A small model ends in the middle, writes code that cannot run, and turns facts around.
These rules find the cases that can be decided without doubt. They cannot find every
wrong statement, and nothing here says that an answer is true.
"""

import ast
import builtins
import re

from app.services.agents.tutor_facts import find_unconfirmed
from app.services.agents.words import shared_words

# How much of an answer's wording must be in the notes to count as taken from them.
MIN_FROM_NOTES = 0.5

CODE_BLOCK = re.compile(r"```([\w+#.-]*)[ \t]*\n?(.*?)```", re.S)
_LOOSE_CODE = re.compile(
    r"^\s*(?:def \w+\(|class \w+[:(]|from [\w.]+ import |import \w+\s*$|@\w+\.\w+\()", re.M
)
_PROMISES_CODE = re.compile(
    r"\b(?:here(?:'s| is)|below is|the following|as follows|like this)\b[^.!?]{0,60}"
    r"\b(?:example|code|snippet|implementation|endpoint)\b|\bas follows\b",
    re.I,
)
_CLOSED = re.compile(r"[.!?)\]\"'`*]$")

# Words that do the opposite of a claim.
_NOT = re.compile(r"\b(?:not|never|neither|nor|no|cannot|without)\b|n't\b|\bnon-", re.I)
_COMPARES = re.compile(
    r"\b(?:unlike|in contrast to|compared (?:to|with)|instead of|rather than)\s+"
    r"(?:the\s+)?\w+(?:\s+(?:requests?|methods?))?,?",
    re.I,
)
_CLAUSES = re.compile(
    r"[.;:!?]\s|,?\s+\b(?:but|while|whereas|however|although|though|because|so that)\b|\n",
    re.I,
)
# "A POST can be made idempotent with a key" is true. "POST creates, making it
# idempotent" is not.
_ON_PURPOSE = re.compile(
    r"\b(?:to make|can make|made|can be idempotent|designed?|key|if|whether|unless)\b", re.I
)
# "This ensures that the update is idempotent" is about the sentence before it.
_POINTS_BACK = re.compile(r"^\W*(?:this|that|it|which|these|so|then|thus)\b", re.I)
_IDEMPOTENT = re.compile(r"\bidempoten(?:t|cy|ce)\b", re.I)
_SAFE = re.compile(r"\bsafe (?:http )?methods?\b|\b(?:is|are) safe\b(?! to)", re.I)
_FASTAPI_MAGIC = re.compile(
    r"\bDepends\b|\bdecorators?\b|\bparameter\b"
    r"|\bFastAPI (?:automatically )?(?:makes|ensures|guarantees|provides|handles)\b"
)
_SAME_RESPONSE = re.compile(
    r"\bidempoten(?:t|ce|cy)\b(?:(?!\bnot\b|n[\u2019']t\b)[^.;])*?"
    r"(?:\b(?:every|each|all)(?: the)? (?:responses?|answers?) (?:is|are|will be|has to be|must be)"
    r"|\b(?:returns?|gives?|gets?|sends?|produces?)(?: back)?) (?:always )?the same"
    r"(?= (?:response|answer|status)|[.,;]|$)",
    re.I,
)
_CHANGES_NOTHING = re.compile(
    r"\bidempoten\w+\b[^,;.]{0,40}\b(?:does not|doesn't|do not|don't|without|never) "
    r"(?:chang|modify|affect)\w* (?:the |any |its )?(?:\w+ )?(?:state|data|server|resource)",
    re.I,
)
_NO_DECORATOR = re.compile(
    r"`?\b(Depends|response_model|status_code|HTTPException)\b`?(?:\(\))? decorator\b", re.I
)
_DEPENDS_IS = re.compile(
    r"\bDepends`? is (?:a|an) (?:\w+ ){0,4}(?:library|package|decorator|module)\b", re.I
)
_STATUS_NAMES = {
    "200": "OK", "201": "Created", "202": "Accepted", "204": "No Content",
    "304": "Not Modified", "400": "Bad Request", "401": "Unauthorized",
    "403": "Forbidden", "404": "Not Found", "405": "Method Not Allowed",
    "409": "Conflict", "429": "Too Many Requests", "500": "Internal Server Error",
    "502": "Bad Gateway", "503": "Service Unavailable", "504": "Gateway Timeout",
}
_STATUS = re.compile(
    rf"\b([1-5]\d\d)\b[\s(`\"':-]{{1,3}}({'|'.join(_STATUS_NAMES.values())})\b"
)


def _names(method: str, text: str) -> bool:
    # In capitals, because "post" and "put" are everyday words.
    return bool(re.search(rf"\b{method}\b", text))


def find_cut(text: str) -> str | None:
    """Say why a text looks unfinished, or return None."""
    if text.count("```") % 2:
        return "the code block is not finished"
    prose = CODE_BLOCK.sub("", text).rstrip()
    ends_with_code = text.rstrip().endswith("```")
    if not ends_with_code and not _CLOSED.search(prose):
        return "the answer stops in the middle"
    if not CODE_BLOCK.search(text) and _PROMISES_CODE.search(prose):
        return "it announces an example and does not give one"
    return None


def drop_announcement(text: str) -> str:
    """Remove a last sentence such as "Here is an example:".

    For an answer that is shown together with a tested example from the notes.
    """
    start, _, last = text.rstrip().rpartition(". ")
    if start and last.endswith(":") and _PROMISES_CODE.search(last):
        return f"{start}."
    return text


def find_bad_code(text: str) -> str | None:
    """Say why a code example cannot run, or return None."""
    if _LOOSE_CODE.search(CODE_BLOCK.sub("", text)):
        return "the code is not in a code block"
    for language, code in CODE_BLOCK.findall(text):
        if not code.strip():
            return "the code block is empty"
        if language.lower() in ("", "py", "python", "python3"):
            problem = _check_python(code, is_certain=bool(language))
        else:
            problem = _check_brackets(code)
        if problem:
            return problem
    return None


def _check_python(code: str, is_certain: bool) -> str | None:
    try:
        tree = ast.parse(code)
    except (SyntaxError, ValueError):
        if not is_certain and not _LOOSE_CODE.search(code):
            return _check_brackets(code)
        return "the Python code is not valid"
    missing = _undefined_names(tree)
    if missing and is_certain:
        return f"the code uses {', '.join(missing[:3])} without defining it"
    return None


def _undefined_names(tree: ast.AST) -> list[str]:
    """List the names that the code reads and never creates or imports."""
    known = set(dir(builtins)) | {"__name__", "__file__"}
    for node in ast.walk(tree):
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            for alias in node.names:
                if alias.name == "*":
                    return []
                known.add((alias.asname or alias.name).split(".")[0])
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            known.add(node.name)
        elif isinstance(node, ast.arg):
            known.add(node.arg)
        elif isinstance(node, ast.ExceptHandler) and node.name:
            known.add(node.name)
        elif isinstance(node, ast.Name) and not isinstance(node.ctx, ast.Load):
            known.add(node.id)
    read = [n.id for n in ast.walk(tree) if isinstance(n, ast.Name)]
    return [name for name in dict.fromkeys(read) if name not in known]


def _check_brackets(code: str) -> str | None:
    """For other languages nothing more can be said without their compilers."""
    without_strings = re.sub(r"\"[^\"\n]*\"|'[^'\n]*'", "", code)
    for opening, closing in ("()", "[]", "{}"):
        if without_strings.count(opening) != without_strings.count(closing):
            return "the code is not complete"
    return None


def find_false_claim(text: str) -> str | None:
    """Return a correction if the text contradicts a fact from the reference notes.

    Each fact is in `app/references`, with its source.
    """
    prose = _COMPARES.sub("", CODE_BLOCK.sub("", text))
    before = ""
    for clause in _CLAUSES.split(prose):
        is_negative = bool(_NOT.search(clause))
        subject = f"{before} {clause}" if _POINTS_BACK.match(clause) else clause
        before = clause
        if _IDEMPOTENT.search(clause):
            if is_negative:
                named = [m for m in ("GET", "PUT", "DELETE") if _names(m, clause)]
                others = _names("POST", clause) or _names("PATCH", clause)
                if named and not others and _says_not_idempotent(clause):
                    return f"{named[0]} is idempotent"
            else:
                if not _ON_PURPOSE.search(clause):
                    if _names("POST", clause):
                        return "POST is not idempotent"
                    if _names("PATCH", clause):
                        return "PATCH is not guaranteed to be idempotent"
                if _FASTAPI_MAGIC.search(subject):
                    return (
                        "no FastAPI decorator, parameter or Depends makes an endpoint "
                        "idempotent: its own code does"
                    )
        if _SAFE.search(clause) and not is_negative:
            for method in ("POST", "PUT", "PATCH", "DELETE"):
                if _names(method, clause):
                    return f"{method} is not a safe method"
    if _CHANGES_NOTHING.search(prose):
        return (
            "idempotent does not mean that nothing changes: repeating the request has "
            "the same effect as sending it once"
        )
    if _SAME_RESPONSE.search(prose):
        return (
            "idempotent is about the effect on the server: the responses to repeated "
            "requests can be different"
        )
    decorator = _NO_DECORATOR.search(prose)
    if decorator:
        return f"{decorator[1]} is not a decorator"
    if _DEPENDS_IS.search(prose):
        return "Depends is a function of FastAPI, not a library or a decorator"
    for code, name in _STATUS.findall(prose):
        if code in _STATUS_NAMES and _STATUS_NAMES[code] != name:
            return f"{code} means {_STATUS_NAMES[code]}"
    return None


def _says_not_idempotent(clause: str) -> bool:
    return bool(
        re.search(r"(?:\bnot|n't|\bnever|\bnon)[ -](?:\w+ ){0,2}idempoten", clause, re.I)
    )


def find_unsupported(text: str, known: str) -> str | None:
    """Say what is not in the notes, for a tutor that may only use them."""
    if CODE_BLOCK.search(text):
        return "do not write code, because the student sees a tested example"
    unknown = find_unconfirmed(text, known)
    if unknown:
        return f"the notes do not say anything about {', '.join(unknown[:3])}"
    if shared_words(text, known) < MIN_FROM_NOTES:
        return "stay closer to the words of the notes"
    return None
