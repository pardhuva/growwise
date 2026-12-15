"""Recalculate skill states stored before question-level evidence existed.

    python -m app.db.recalculate_skill_states                      # dry run
    python -m app.db.recalculate_skill_states --apply backup.json  # save changes

Adds the missing question references to old assessment evidence, then recomputes
the affected skill states. Attempts, answers, evidence and progress history are
never changed. Running it again does nothing.
"""

import argparse
import json
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path

from sqlalchemy.orm import Session, selectinload

from app.db.session import SessionLocal
from app.models.assessment import Assessment
from app.models.intelligence import (
    LearningEvidence,
    LearningEvidenceQuestion,
    StudentSkillState,
)
from app.services.intelligence_service import (
    BASELINE_ASSESSMENT,
    GradedQuestion,
    grade_assessment_evidence,
    lock_student,
    recompute_student_skill_state,
)

StateValues = dict[str, object]


@dataclass
class Recalculation:
    """What was changed. `states` holds `(before, after)` column values."""

    linked_questions: int = 0
    states: list[tuple[StateValues, StateValues]] = field(default_factory=list)


def _values(state: StudentSkillState) -> StateValues:
    return {name: getattr(state, name) for name in state.__table__.columns.keys()}


def _link_questions(db: Session, user_id: int) -> tuple[int, set[int]]:
    """Add missing question references; return their number and affected skills."""
    unlinked = (
        db.query(LearningEvidence)
        .options(selectinload(LearningEvidence.questions))
        .filter(
            LearningEvidence.user_id == user_id,
            LearningEvidence.source_type == BASELINE_ASSESSMENT,
            ~LearningEvidence.questions.any(),
        )
        .order_by(LearningEvidence.id)
        .all()
    )
    graded: dict[tuple[int, int, int | None], list[GradedQuestion]] = defaultdict(list)
    assessments = db.query(Assessment).filter(
        Assessment.user_id == user_id,
        Assessment.status == "submitted",
        Assessment.id.in_({event.source_id for event in unlinked}),
    )
    for assessment in assessments:
        for item in grade_assessment_evidence(db, assessment):
            graded[assessment.id, item.skill_id, item.topic_id].append(item)

    linked = 0
    skill_ids: set[int] = set()
    for event in unlinked:
        for item in graded[event.source_id, event.skill_id, event.topic_id]:
            event.questions.append(
                LearningEvidenceQuestion(
                    user_id=user_id,
                    question_id=item.question_id,
                    difficulty=item.difficulty,
                    is_correct=item.is_correct,
                    counts_as_evidence=item.counts_as_evidence,
                )
            )
            linked += 1
            skill_ids.add(event.skill_id)
    db.flush()
    return linked, skill_ids


def recalculate_skill_states(db: Session) -> Recalculation:
    """Bring old skill states up to the current rules. The caller commits."""
    result = Recalculation()
    user_ids = [
        row[0]
        for row in db.query(StudentSkillState.user_id)
        .distinct()
        .order_by(StudentSkillState.user_id)
    ]
    for user_id in user_ids:
        lock_student(db, user_id)
        linked, skill_ids = _link_questions(db, user_id)
        result.linked_questions += linked
        states = (
            db.query(StudentSkillState)
            .filter(StudentSkillState.user_id == user_id)
            .order_by(StudentSkillState.skill_id)
            .all()
        )
        for state in states:
            if state.evidence_units is not None and state.skill_id not in skill_ids:
                continue
            before = _values(state)
            recompute_student_skill_state(db, user_id, state.skill_id)
            result.states.append((before, _values(state)))
    return result


def run(db: Session, backup_path: Path | None) -> None:
    """Print every change, then save it if a backup path is given, else undo it."""
    try:
        result = recalculate_skill_states(db)
        for before, after in result.states:
            print(
                f"student {before['user_id']} skill {before['skill_id']}: "
                + " -> ".join(
                    f"{v['proficiency_score']} {v['proficiency_band']} "
                    f"(confidence {v['confidence_score']})"
                    for v in (before, after)
                )
            )
        print(
            f"{result.linked_questions} question(s) linked, "
            f"{len(result.states)} skill state(s) recalculated."
        )
        if backup_path is None:
            db.rollback()
            print("Dry run: nothing was saved.")
            return
        # Mode "x" refuses to overwrite an earlier backup.
        with backup_path.open("x", encoding="utf-8") as file:
            json.dump([before for before, _ in result.states], file, indent=2, default=str)
        db.commit()
        print(f"Saved. Previous skill states are in {backup_path}.")
    except Exception:
        db.rollback()
        raise


def main() -> None:
    parser = argparse.ArgumentParser(description="Recalculate old skill states.")
    parser.add_argument(
        "--apply",
        metavar="BACKUP_FILE",
        type=Path,
        help="save the changes, writing the previous skill states to this new file",
    )
    args = parser.parse_args()
    with SessionLocal() as db:
        run(db, args.apply)


if __name__ == "__main__":
    main()
