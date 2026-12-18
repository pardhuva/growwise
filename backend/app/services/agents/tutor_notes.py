"""Finds the Growwise notes that help with a student's question.

A note is a question the student already answered, with its right answer and its
explanation. The search compares words. There is no search index and no model.

Only the tutor uses this. The Interview Agent keeps `context.read_sources` and
`words.shared_words`, so a change here cannot change its measured behavior.
"""

import math
import re
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass

from app.services.agents.contracts import LearningTurn, TutorNote
from app.services.agents.words import key_words

# How many notes the model gets at most. More of them confuse a small model.
MAX_NOTES = 3
# Words of the question before help to understand a follow-up, but count less.
EARLIER_WEIGHT = 0.5
# How much of the question's wording a note must have to count as being about it.
# Chosen on `evaluation/tutor/practice.json`.
MIN_MATCH = 0.25

# Common in questions, but they say nothing about the subject.
_FILLER = key_words(
    "my me am us our happen happens work works working want need thing things right "
    "correct fine ok okay question tell explain show example examples mean means say "
    "know think really still now again please help understand find look way do done "
    "simple small short better best good bad wrong problem instead exactly always "
    "another give gave tell never here there after before when first last next let see sure"
)
# What a follow-up is often about. Alone, none of them says anything.
FOLLOW_UP_WORDS = key_words(
    "advantage disadvantage downside benefit drawback risk cost slow fast faster slower "
    "difference different compare example code useful useless important possible "
    "alternative option opposite reason purpose step part kind type case rule limit "
    "start stop begin end break fix solve avoid prevent change create write read use "
    "detail word line simpler easier easy hard difficult safe dangerous necessary "
    "required optional often usually long big large repeat understand"
)
_POINTS_BACK = re.compile(r"\b(it|its|that|this|they|them|those|these|one|ones|another)\b", re.I)
_CONTINUES = re.compile(r"^\W*(and|so|but|then|or|also|(what|how) about)\b", re.I)


@dataclass(frozen=True)
class FoundNote:
    note: TutorNote
    # From 0 to 1: how much of the question's wording is in the note.
    match: float


def subject_words(text: str) -> set[str]:
    """Return the words that can say what a question is about."""
    return key_words(text) - _FILLER


def is_follow_up(question: str, earlier: Sequence[LearningTurn]) -> bool:
    """Say whether a question needs the one before it to make sense.

    "Why?" does. "What is a thread?" is short too, but it is a question of its own.
    """
    return bool(earlier) and (
        subject_words(question) <= FOLLOW_UP_WORDS
        or bool(_POINTS_BACK.search(question) or _CONTINUES.search(question))
    )


def find_notes(
    question: str,
    earlier: Sequence[LearningTurn],
    notes: Sequence[TutorNote],
    skill_name: str,
) -> list[FoundNote]:
    """Return the closest notes, best first.

    A word counts more when fewer of the student's notes have it. The skill's name is
    in most questions and notes, so it does not connect them.
    """
    texts = [key_words(" ".join([n.title, n.question, n.answer, n.text])) for n in notes]
    notes_with = Counter(word for words in texts for word in words)

    def weigh(word: str) -> float:
        return math.log(1 + len(notes) / max(notes_with[word], 0.5))

    weights = {word: weigh(word) for word in subject_words(question)}
    if is_follow_up(question, earlier):
        for word in subject_words(earlier[-1].question) - weights.keys():
            weights[word] = EARLIER_WEIGHT * weigh(word)
    # Unless it is all there is, as in "What is authentication?".
    others = {w: v for w, v in weights.items() if w not in key_words(skill_name)}
    weights = others or weights
    total = sum(weights.values())
    if not total:
        return []
    found = [
        FoundNote(note, sum(weights[w] for w in weights.keys() & words) / total)
        for note, words in zip(notes, texts)
    ]
    # Notes without any shared word are left out. Equal ones keep their order.
    ranked = sorted((f for f in found if f.match), key=lambda f: -f.match)
    return ranked[:MAX_NOTES]
