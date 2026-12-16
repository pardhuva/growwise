"""Add reviewed questions from a private file.

    python -m app.db.import_questions ../private-questions/batch.json

Questions in this repository are public, and so are their answers. New ones
therefore stay in a file outside Git, and only the database receives them.

Only approved questions are added. The wording of a question that is already in
the database never changes, because students have been graded on it: retire it
and add a new one instead. Nothing is saved unless the whole file is correct.
"""

import json
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, StringConstraints, ValidationError, model_validator
from sqlalchemy.orm import Session

from app.db.question_bank import _mcq, _typed
from app.db.session import SessionLocal
from app.models.catalog import Question, Skill, Topic
from app.services.scoring import DEFAULT_POLICY

# A first assessment and two retakes. A student who first got everything wrong
# and then everything right is at 55.6% after one retake and 73.8% after two, and
# a skill counts as met from 70%. Fewer questions make that recovery impossible.
MINIMUM_PER_SKILL = 3 * DEFAULT_POLICY.min_questions_for_band
# One more retake. Students who now know 90% of a skill show it within two
# retakes about 78% of the time, and within three about 91%.
TARGET_PER_SKILL = 4 * DEFAULT_POLICY.min_questions_for_band

Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


class QuestionFileError(Exception):
    """Raised when a question file cannot be imported as it is."""


class QuestionDraft(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: Literal["needs_review", "approved"]
    # The person who checked the answer, the wrong options and the wording.
    reviewed_by: Text | None = None
    skill: Text
    topic: Text
    difficulty: Literal["beginner", "intermediate", "advanced"]
    prompt: Text
    answer: Text
    # Three wrong options make a multiple-choice question. Without them it is typed.
    wrong: list[Text] | None = None
    also_accepted: list[Text] = []
    explanation: Text

    @model_validator(mode="after")
    def check_consistency(self) -> Self:
        if self.status == "approved" and not self.reviewed_by:
            raise ValueError("an approved question needs reviewed_by")
        if self.wrong is not None:
            if len({self.answer, *self.wrong}) != 4 or len(self.wrong) != 3:
                raise ValueError("wrong needs three options, all different")
            if self.also_accepted:
                raise ValueError("also_accepted is only for typed questions")
        return self


class QuestionFile(BaseModel):
    model_config = ConfigDict(extra="forbid")

    questions: list[QuestionDraft] = []
    # Exact wording of questions that students should no longer get.
    retired: list[Text] = []


def import_questions(db: Session, file: QuestionFile) -> dict[str, int]:
    """Add approved questions and retire listed ones. Safe to run again."""
    skills = {skill.slug: skill for skill in db.query(Skill)}
    topics = {(topic.skill_id, topic.slug): topic for topic in db.query(Topic)}
    known = {question.prompt: question for question in db.query(Question)}
    counts = {"added": 0, "unchanged": 0, "waiting_for_review": 0, "retired": 0}

    prompts = Counter(draft.prompt for draft in file.questions)
    problems = [f"Listed twice: {p}" for p, count in prompts.items() if count > 1]
    problems += [
        f"Both listed and retired: {prompt}" for prompt in file.retired if prompt in prompts
    ]
    problems += [f"Unknown question: {p}" for p in file.retired if p not in known]

    for draft in file.questions:
        skill = skills.get(draft.skill)
        topic = topics.get((skill.id, draft.topic)) if skill else None
        if topic is None:
            problems.append(f"Unknown skill or topic: {draft.skill}/{draft.topic}")
            continue
        if draft.status != "approved":
            counts["waiting_for_review"] += 1
            continue
        if draft.wrong is None:
            fields = _typed(
                draft.skill, draft.topic, draft.difficulty, draft.prompt,
                draft.answer, draft.also_accepted, draft.explanation,
            )  # fmt: skip
        else:
            fields = _mcq(
                draft.skill, draft.topic, draft.difficulty, draft.prompt,
                draft.answer, tuple(draft.wrong), draft.explanation,
            )  # fmt: skip
        del fields["skill_slug"], fields["topic_slug"]
        existing = known.get(draft.prompt)
        if existing is None:
            db.add(Question(skill_id=skill.id, topic_id=topic.id, **fields))
            counts["added"] += 1
        elif existing.skill_id == skill.id and all(
            getattr(existing, name) == value for name, value in fields.items()
        ):
            counts["unchanged"] += 1
        else:
            problems.append(f"Already saved with other content: {draft.prompt}")

    if problems:
        db.rollback()
        raise QuestionFileError("\n".join(problems))
    for prompt in file.retired:
        if known[prompt].is_active:
            known[prompt].is_active = False
            counts["retired"] += 1
    db.commit()
    return counts


def skills_below_target(db: Session) -> list[tuple[str, int]]:
    """List skills with too few questions, the emptiest first."""
    counts: dict[int, int] = defaultdict(int)
    for (skill_id,) in db.query(Question.skill_id).filter(Question.is_active.is_(True)):
        counts[skill_id] += 1
    short = [
        (skill.name, counts[skill.id])
        for skill in db.query(Skill)
        if counts[skill.id] < TARGET_PER_SKILL
    ]
    return sorted(short, key=lambda item: (item[1], item[0]))


def read_file(path: Path) -> QuestionFile:
    try:
        return QuestionFile.model_validate(json.loads(path.read_text("utf-8")))
    except (OSError, ValueError) as exc:
        if isinstance(exc, ValidationError):
            lines = [
                f"{'.'.join(str(part) for part in error['loc'])}: {error['msg']}"
                for error in exc.errors(include_input=False)
            ]
            raise QuestionFileError("\n".join(lines)) from exc
        raise QuestionFileError(str(exc)) from exc


def main() -> None:
    if len(sys.argv) != 2:
        raise SystemExit("Usage: python -m app.db.import_questions FILE")
    with SessionLocal() as db:
        try:
            print(import_questions(db, read_file(Path(sys.argv[1]))))
        except QuestionFileError as exc:
            raise SystemExit(f"Nothing was imported.\n{exc}") from None
        for name, count in skills_below_target(db):
            note = " (too few to recover from a bad start)" if count < MINIMUM_PER_SKILL else ""
            print(f"{name}: {count} of {TARGET_PER_SKILL}{note}")


if __name__ == "__main__":
    main()
