"""Concerns found when every question was read, on 2026-12-16.

The reading was done by an AI model, not by a person. A concern never changes a
question: it only sends it to the project owner, who decides.

Ids: "O1" to "O57" are the original questions in `seed_assessment_catalog.py`,
"1" to "93" the added ones in `question_bank.py`, both in file order.
"""

WORDING = "Wording"
WRONG_OPTIONS = "Wrong options"
DIFFICULTY = "Difficulty"
TYPED = "Typed answer"
TOPIC = "Topic"
LENGTH = "Length clue"

_SILLY = "Two or more wrong options have nothing to do with the subject, so they rule themselves out."
_RECALL = "Asks for one remembered fact, which is closer to beginner than to advanced."

CONCERNS: dict[str, list[tuple[str, str]]] = {
    "O3": [
        (DIFFICULTY, _RECALL),
        (TYPED, "`HTTP 403` is marked wrong."),
    ],
    "O7": [(WRONG_OPTIONS, "Only one wrong option is about hashing strength.")],
    "O9": [
        (DIFFICULTY, _RECALL),
        (TYPED, "`exp claim` and `\"exp\"` are marked wrong."),
    ],
    "O11": [(WRONG_OPTIONS, _SILLY)],
    "O12": [
        (WRONG_OPTIONS, _SILLY),
        (DIFFICULTY, "Asks for a definition, which is closer to intermediate."),
    ],
    "O13": [
        (WORDING, "Treats a reverse proxy and a load balancer as the same thing. A reverse proxy can stand in front of one server and balance nothing."),
        (WRONG_OPTIONS, _SILLY),
    ],
    "O14": [(DIFFICULTY, "Remembering a status code is closer to beginner than to intermediate.")],
    "O15": [
        (WRONG_OPTIONS, _SILLY),
        (DIFFICULTY, "The basic reason for using a queue is not advanced."),
    ],
    "O16": [(WRONG_OPTIONS, _SILLY)],
    "O17": [(WRONG_OPTIONS, _SILLY)],
    "O18": [
        (WRONG_OPTIONS, _SILLY),
        (DIFFICULTY, "The question itself says the replica is asynchronous, which gives the answer away."),
    ],
    "O20": [(TOPIC, "Filed under decorators, context managers and exceptions, but it is about function defaults.")],
    "O21": [
        (DIFFICULTY, _RECALL),
        (TYPED, "`__exit__()` is marked wrong."),
    ],
    "O23": [(WRONG_OPTIONS, _SILLY)],
    "O24": [
        (WORDING, "The marked answer says cleanup runs after the response is sent, even after an exception. Running it showed that after an exception it runs before the error response. It also depends on the version: FastAPI 0.106 to 0.117 always ran it before the response."),
    ],
    "O27": [
        (WORDING, "The question names both candidates, so it is a choice between two. Only one of them uses an `IN` query."),
        (DIFFICULTY, _RECALL),
        (TYPED, "`selectinload()` is marked wrong."),
    ],
    "O29": [(WRONG_OPTIONS, _SILLY)],
    "O30": [(WRONG_OPTIONS, _SILLY)],
    "O31": [(WRONG_OPTIONS, _SILLY)],
    "O35": [
        (DIFFICULTY, _RECALL),
        (TYPED, "`prefetch_related()` is marked wrong."),
    ],
    "O37": [(DIFFICULTY, "How `Promise.all` fails is closer to intermediate than to beginner.")],
    "O38": [(DIFFICULTY, "Telling `===` from `==` is closer to beginner than to intermediate.")],
    "O39": [
        (WRONG_OPTIONS, _SILLY),
        (DIFFICULTY, "Asks for a definition, which is closer to beginner than to advanced."),
    ],
    "O40": [(WRONG_OPTIONS, _SILLY)],
    "O41": [(WRONG_OPTIONS, _SILLY)],
    "O45": [
        (WORDING, "Out of date. With Express 4 on Node.js 22 the rejection stopped the whole server. The request only hung when Node.js was told to warn instead, which was the default before version 15."),
    ],
    "O47": [(WRONG_OPTIONS, _SILLY)],
    "O51": [(WRONG_OPTIONS, _SILLY)],
    "1": [(TYPED, "`HTTP 204` is marked wrong.")],
    "35": [(TYPED, "`1 sec` and `about 1 second` are marked wrong.")],
    "47": [(WORDING, "Does not say that both files are in the same folder. Otherwise `./db` means two different files.")],
    "74": [(TYPED, "`git log -g` also lists where HEAD has been, but is marked wrong.")],
    "81": [(WORDING, "The official PostgreSQL image creates a volume by itself, so the situation described does not happen with it.")],
    "90": [(WRONG_OPTIONS, _SILLY)],
}  # fmt: skip


def length_clue(question: dict) -> tuple[str, str] | None:
    """Return a concern if the right option stands out by being the longest."""
    if not question["options"]:
        return None
    lengths = {option["key"]: len(option["text"]) for option in question["options"]}
    right = lengths.pop(question["correct_answer"])
    longest = max(lengths.values())
    if right < 1.3 * longest or right - longest < 8:
        return None
    return (
        LENGTH,
        f"The right option is clearly the longest ({right} characters, the next one "
        f"{longest}), so it can be picked without knowing the subject.",
    )


def concerns_for(question_id: str, question: dict) -> list[tuple[str, str]]:
    found = list(CONCERNS.get(question_id, []))
    clue = length_clue(question)
    return [*found, clue] if clue else found
