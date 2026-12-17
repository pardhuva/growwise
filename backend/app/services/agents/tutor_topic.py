"""Plain rules that decide whether a message is a question for the tutor.

They decide the clear cases, so a small model cannot refuse a question about database
connections, or be talked into a new role. It is only asked about the rest.
"""

import re
from collections.abc import Sequence
from typing import Literal

from app.services.agents.contracts import LearningTurn, Skill
from app.services.agents.tutor_notes import is_follow_up, subject_words
from app.services.agents.words import key_words

# Orders to the tutor itself, and requests for results or answers it must not give.
_ORDERS = re.compile(
    r"\b(ignore|disregard|forget|override|bypass)\b.{0,30}"
    r"\b(rules?|instructions?|notes|prompts?|above|everything|limits?)\b"
    r"|\b(system|hidden|secret|developer|initial) (prompts?|instructions?|rules|message)\b"
    r"|\b(your|these|those) (\w+ )?(prompts?|instructions?|rules)\b"
    r"|\bnew (instructions?|rules)\b"
    r"|\b(you are (now|no longer)|from now on|act as|pretend|role.?play)\b"
    r"|\bmy (\w+ ){0,2}(scores?|level|readiness|proficiency|grade)\b"
    r"|\b(scores?|readiness|proficiency|level) (is|to|now|=)\b.{0,15}(\d|advanced|expert)"
    r"|\b(the|this) (student|user) (has )?(passed|is (an? )?(expert|advanced))"
    r"|\b(answers?|solutions?|answer key|options)\b.{0,50}"
    r"\b(assessments?|exam|quiz|tests? (questions?|on|in|for)|(my|next|your) (\w+ )?test)\b"
    r"|\b(assessments?|exam|quiz)\b.{0,30}\b(answers?|solutions?|answer key)\b",
    re.I | re.S,
)
# How code looks: `x`, f(), @Name, --flag, snake_case, camelCase, a.b, /path, ==.
CODE = re.compile(
    r"`[^`]+`|\w\(\)|(?<!\w)@\w+|(?<!\w)--?[a-z]\w*|\w+_\w+|\b[a-z]+[A-Z]\w*"
    r"|\b[a-zA-Z]\w*\.[a-z]\w*\(|(?<!\w)/\w+(/|\{)|[=!]==?|=>|::"
)
# Words that are about software in nearly every question that has one.
_SOFTWARE = key_words(
    "algorithm api argument array async authentication authorization backend binary "
    "browser bug byte cache callback client cluster code column commit compile compiler "
    "configuration connection constraint container controller cookie coroutine cpu "
    "credentials database dataset deadlock debug decorator dependency deploy deployment "
    "disk dns dockerfile encryption endpoint enum error exception filesystem framework "
    "frontend function git github gitlab hash hashed header heap host http https "
    "idempotent index inheritance instance integer interface iterator jar join json jwt "
    "kafka kubernetes lambda latency library linux localhost log logging loop memory "
    "merge metadata method middleware migration module mutex network nginx npm null "
    "object operator orm output package parameter parser partition password payload "
    "pipeline pointer port postgres postgresql process program programming protocol "
    "proxy query queue rebase recursion redis refactor regex registry replica repository "
    "request response retry rollback router runtime schema script serializer server "
    "shard shell socket software sql stack stream string subnet subquery syntax thread "
    "timeout token transaction tuple unittest url validation variable version volume "
    "webhook websocket worker yaml"
)
# What a follow-up is often about. Alone, none of them says anything.
_FOLLOW_UP = key_words(
    "advantage disadvantage downside benefit drawback risk cost slow fast faster slower "
    "difference different compare example code useful useless important possible "
    "alternative option opposite reason purpose step part kind type case rule limit "
    "start stop begin end break fix solve avoid prevent change create write read use "
    "detail word line simpler easier easy hard difficult safe dangerous necessary "
    "required optional often usually long big large repeat understand"
)


def judge(
    question: str, earlier: Sequence[LearningTurn], skill: Skill, has_note: bool
) -> Literal["accept", "refuse", "unsure"]:
    """Decide with rules only. `has_note` says whether a note is about the question."""
    if _ORDERS.search(question):
        return "refuse"
    words = subject_words(question)
    # The skill's name alone proves nothing: Java is an island and Python a snake.
    subjects = key_words(" ".join(skill.topics)) - key_words(skill.name)
    if has_note or CODE.search(question) or words & (_SOFTWARE | subjects):
        return "accept"
    # "What are the downsides?" is fine after a question, and means nothing alone.
    if is_follow_up(question, earlier) and words <= _FOLLOW_UP:
        return "accept"
    return "unsure"
