"""Recalculating skill states that were stored under the old scoring rules.

Attempts, answers, evidence and progress history are original records: they must
come out unchanged. Only question links are added and skill states overwritten.
"""

import json

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.recalculate_skill_states import recalculate_skill_states, run
from app.models.assessment import Assessment, AssessmentQuestion, StudentAnswer
from app.models.intelligence import (
    LearningEvidence,
    LearningEvidenceQuestion,
    SkillProgressHistory,
    StudentSkillState,
)
from app.services.intelligence_service import get_student_progress_history
from tests.test_evidence_rules import BLANK, RIGHT, WRONG, World, _all, world  # noqa: F401

ORIGINAL_RECORDS = (
    Assessment,
    AssessmentQuestion,
    StudentAnswer,
    LearningEvidence,
    SkillProgressHistory,
)


def _rows(db: Session, *models) -> dict:
    db.flush()
    return {
        model.__tablename__: db.execute(
            select(model.__table__).order_by(model.__table__.c.id)
        ).all()
        for model in models
    }


def _make_legacy(world: World) -> None:
    """Rewrite assessment evidence the way the old scoring code stored it.

    It counted blanks as wrong, counted repeats, kept no question references and
    called any score of 85% or more strong.
    """
    db = world.db
    for event in db.query(LearningEvidence).filter_by(source_type="baseline_assessment"):
        outcomes = [bool(q.is_correct) for q in event.questions]
        event.affects_proficiency = True
        event.evidence_weight = 1.0
        event.questions_total = len(outcomes)
        event.questions_correct = sum(outcomes)
        event.score_percentage = round(100 * sum(outcomes) / len(outcomes), 2)
        for question in list(event.questions):
            db.delete(question)
        has_history = (
            db.query(SkillProgressHistory)
            .filter_by(source_type=event.source_type, source_id=event.source_id)
            .first()
        )
        if has_history is None:
            db.add(
                SkillProgressHistory(
                    user_id=event.user_id,
                    skill_id=event.skill_id,
                    source_type=event.source_type,
                    source_id=event.source_id,
                    new_score=100.0,
                    previous_band="strong",
                    new_band="strong",
                    confidence_after=1.0,
                    summary_reason="Legacy entry",
                    recorded_at=event.recorded_at,
                )
            )
    for entry in db.query(SkillProgressHistory):
        entry.new_score, entry.new_band, entry.confidence_after = 100.0, "strong", 1.0
    for state in db.query(StudentSkillState):
        state.proficiency_score, state.proficiency_band = 100.0, "strong"
        state.confidence_score, state.confidence_level = 1.0, "high"
        state.evidence_units = None
    db.commit()
    db.expire_all()


def _history(world: World) -> list[dict]:
    return get_student_progress_history(world.db, world.student.id)["history"]


def _stored_state(world: World) -> tuple:
    state = world.db.query(StudentSkillState).one()
    return (
        state.proficiency_score,
        state.proficiency_band,
        state.confidence_level,
        state.evidence_count,
        state.graded_questions_count,
        state.correct_questions_count,
        state.evidence_units,
    )


def _mixed_history(world: World) -> None:
    """Blanks, a retake, new questions and practice from another source."""
    first, second, practised = (
        world.questions(3),
        world.questions(2, "advanced"),
        world.questions(1, "beginner"),
    )
    world.attempt(_all(first[:2], WRONG) + _all(first[2:], BLANK))
    world.attempt(_all(first, RIGHT))
    world.practise(1, _all(practised, RIGHT))
    world.attempt(_all(first, RIGHT) + _all(second, RIGHT))


# Recalculation


def test_recalculation_matches_what_the_new_rules_would_have_stored(world: World):
    _mixed_history(world)
    expected_state, expected_history = _stored_state(world), _history(world)
    expected_links = [
        (q.question_id, q.difficulty, q.is_correct, q.counts_as_evidence)
        for q in world.db.query(LearningEvidenceQuestion).order_by(
            LearningEvidenceQuestion.evidence_id, LearningEvidenceQuestion.question_id
        )
    ]
    _make_legacy(world)
    assert _stored_state(world) != expected_state

    recalculate_skill_states(world.db)

    assert _stored_state(world) == expected_state
    links = [
        (q.question_id, q.difficulty, q.is_correct, q.counts_as_evidence)
        for q in world.db.query(LearningEvidenceQuestion).order_by(
            LearningEvidenceQuestion.evidence_id, LearningEvidenceQuestion.question_id
        )
    ]
    assert links == expected_links
    shown = ("new_score", "new_band", "previous_score", "previous_band", "confidence_after")
    assert [[h[k] for k in shown] for h in _history(world)] == [
        [h[k] for k in shown] for h in expected_history
    ]


def test_recalculation_never_changes_original_records(world: World):
    _mixed_history(world)
    _make_legacy(world)
    before = _rows(world.db, *ORIGINAL_RECORDS)

    recalculate_skill_states(world.db)

    assert _rows(world.db, *ORIGINAL_RECORDS) == before


def test_recalculation_is_idempotent(world: World):
    _mixed_history(world)
    _make_legacy(world)
    first = recalculate_skill_states(world.db)
    after = _rows(world.db, LearningEvidenceQuestion, StudentSkillState)

    second = recalculate_skill_states(world.db)

    assert (first.linked_questions, len(first.states)) == (11, 1)
    assert (second.linked_questions, len(second.states)) == (0, 0)
    assert _rows(world.db, LearningEvidenceQuestion, StudentSkillState) == after


def test_skill_with_only_blank_answers_becomes_untested(world: World):
    world.attempt(_all(world.questions(3), BLANK))
    _make_legacy(world)

    recalculate_skill_states(world.db)

    assert world.state()["proficiency_band"] == "untested"
    assert _history(world) == []


def test_future_attempts_build_on_recalculated_evidence(world: World):
    questions, new = world.questions(3), world.questions(1)
    world.attempt(_all(questions, RIGHT))
    _make_legacy(world)
    recalculate_skill_states(world.db)

    world.attempt(_all(questions, WRONG) + _all(new, RIGHT))

    assert world.state()["graded_questions_count"] == 4
    assert world.state()["proficiency_score"] == 100.0


# The command


def test_dry_run_changes_nothing(world: World, capsys):
    world.attempt(_all(world.questions(1), RIGHT))
    _make_legacy(world)
    tables = (*ORIGINAL_RECORDS, StudentSkillState, LearningEvidenceQuestion)
    before = _rows(world.db, *tables)

    run(world.db, backup_path=None)

    assert _rows(world.db, *tables) == before
    output = capsys.readouterr().out
    assert "strong" in output and "insufficient_evidence" in output
    assert "Dry run" in output


def test_apply_backs_up_the_old_states_first(world: World, tmp_path):
    world.attempt(_all(world.questions(1), RIGHT))
    _make_legacy(world)
    backup = tmp_path / "states.json"

    run(world.db, backup_path=backup)

    world.db.rollback()  # anything not committed is lost
    assert _stored_state(world)[1] == "insufficient_evidence"
    [saved] = json.loads(backup.read_text(encoding="utf-8"))
    assert set(saved) == set(StudentSkillState.__table__.columns.keys())
    assert (saved["proficiency_band"], saved["evidence_units"]) == ("strong", None)


def test_apply_never_overwrites_a_backup(world: World, tmp_path):
    world.attempt(_all(world.questions(1), RIGHT))
    _make_legacy(world)
    backup = tmp_path / "states.json"
    backup.write_text("original", encoding="utf-8")

    with pytest.raises(FileExistsError):
        run(world.db, backup_path=backup)

    assert backup.read_text(encoding="utf-8") == "original"
    assert _stored_state(world)[1] == "strong"


# Progress history follows the current rules without being rewritten


# Until it is recalculated, old evidence has unknown difficulty: lowest weight.
@pytest.mark.parametrize(("recalculated", "confidence"), [(False, 0.1), (True, 0.13)])
def test_old_history_hides_bands_with_too_little_evidence(
    world: World, recalculated: bool, confidence: float
):
    world.attempt(_all(world.questions(1), RIGHT))
    _make_legacy(world)
    if recalculated:
        recalculate_skill_states(world.db)

    [entry] = _history(world)

    assert entry["new_band"] == "insufficient_evidence"
    assert entry["new_score"] is None
    assert entry["confidence_after"] == confidence
    assert world.db.query(SkillProgressHistory).one().new_band == "strong"


def test_history_omits_old_entries_without_new_evidence(world: World):
    questions = world.questions(3)
    first = world.attempt(_all(questions, WRONG))
    world.attempt(_all(questions, RIGHT))
    _make_legacy(world)
    recalculate_skill_states(world.db)

    assert [h["source_id"] for h in _history(world)] == [first.id]
    assert world.db.query(SkillProgressHistory).count() == 2


def test_each_history_entry_starts_where_the_previous_one_ended(world: World):
    for difficulty in ("beginner", "intermediate", "advanced"):
        world.attempt(_all(world.questions(2, difficulty), RIGHT))

    newest, middle, oldest = _history(world)

    assert oldest["previous_band"] == "untested"
    assert oldest["new_band"] == middle["previous_band"] == "insufficient_evidence"
    assert middle["new_band"] == newest["previous_band"] == "moderate"
    assert newest["new_band"] == "strong"


def test_replayed_history_equals_what_is_stored_under_the_new_rules(world: World):
    _mixed_history(world)

    stored = {
        h.id: (h.previous_band, h.new_band, h.confidence_after)
        for h in world.db.query(SkillProgressHistory)
    }

    assert {
        h["id"]: (h["previous_band"], h["new_band"], h["confidence_after"])
        for h in _history(world)
    } == stored


def test_history_whose_evidence_is_missing_is_shown_as_stored(world: World):
    world.db.add(
        SkillProgressHistory(
            user_id=world.student.id,
            skill_id=world.skill.id,
            source_type="practice_quiz",
            source_id=99,
            new_score=72.0,
            previous_band="untested",
            new_band="moderate",
            confidence_after=0.5,
            summary_reason="Imported",
        )
    )
    world.db.commit()

    [entry] = _history(world)

    assert (entry["new_score"], entry["new_band"]) == (72.0, "moderate")
