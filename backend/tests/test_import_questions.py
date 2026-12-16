import json

import pytest

from app.db.import_questions import (
    MINIMUM_PER_SKILL,
    QuestionFile,
    QuestionFileError,
    import_questions,
    read_file,
    skills_below_target,
)
from app.db.seed_assessment_catalog import QUESTIONS, seed_assessment_catalog
from app.models.catalog import Question
from app.services.scoring import classify_proficiency_band

TYPED = {
    "status": "approved",
    "reviewed_by": "Owner",
    "skill": "docker",
    "topic": "docker-images",
    "difficulty": "beginner",
    "prompt": "Typed?",
    "answer": "yes",
    "also_accepted": ["y"],
    "explanation": "Because.",
}
CHOICE = {
    **{key: value for key, value in TYPED.items() if key != "also_accepted"},
    "prompt": "Choice?",
    "wrong": ["no", "maybe", "never"],
}


@pytest.fixture()
def db(db_session):
    seed_assessment_catalog(db_session)
    return db_session


def _import(db, *questions: dict, retired: tuple = ()) -> dict[str, int]:
    file = QuestionFile.model_validate(
        {"questions": list(questions), "retired": list(retired)}
    )
    return import_questions(db, file)


def test_only_approved_questions_are_added_and_only_once(db):
    waiting = {**TYPED, "prompt": "Draft?", "status": "needs_review"}

    first = _import(db, TYPED, CHOICE, waiting)
    second = _import(db, TYPED, CHOICE, waiting)

    assert (first["added"], first["waiting_for_review"]) == (2, 1)
    assert (second["added"], second["unchanged"]) == (0, 2)
    assert db.query(Question).filter_by(prompt="Draft?").count() == 0
    choice = db.query(Question).filter_by(prompt="Choice?").one()
    texts = {option["key"]: option["text"] for option in choice.options}
    assert texts[choice.correct_answer] == "yes"
    assert len(texts) == 4


def test_saved_questions_are_never_rewritten(db):
    _import(db, TYPED)
    with pytest.raises(QuestionFileError, match="other content"):
        _import(db, CHOICE, {**TYPED, "answer": "no"})
    assert db.query(Question).filter_by(prompt="Typed?").one().correct_answer == "yes"
    assert db.query(Question).filter_by(prompt="Choice?").count() == 0


def test_retired_questions_stay_retired_after_seeding(db):
    prompt = QUESTIONS[0]["prompt"]
    assert _import(db, retired=(prompt,))["retired"] == 1
    seed_assessment_catalog(db)
    assert db.query(Question).filter_by(prompt=prompt).one().is_active is False


@pytest.mark.parametrize(
    ("change", "problem"),
    [
        ({"reviewed_by": None}, "reviewed_by"),
        ({"topic": "nope"}, "Unknown skill or topic"),
        ({"difficulty": "hard"}, "difficulty"),
        ({"wrong": ["yes", "no", "maybe"], "also_accepted": []}, "all different"),
        ({"extra": 1}, "extra"),
    ],
)
def test_wrong_files_are_refused(db, tmp_path, change, problem):
    path = tmp_path / "questions.json"
    path.write_text(json.dumps({"questions": [{**TYPED, **change}]}), "utf-8")
    with pytest.raises(QuestionFileError, match=problem):
        import_questions(db, read_file(path))


def test_the_minimum_is_the_least_that_allows_a_full_recovery():
    """Wrong once, then right every time. See `_score_evidence` for the weights."""

    def score(retakes: int) -> float:
        weights = [0.8**age for age in range(retakes + 1)]  # Newest first.
        return 100 * sum(weights[:-1]) / sum(weights)

    bands = [classify_proficiency_band(score(n), 3 * (n + 1), 99) for n in (1, 2)]
    assert bands == ["developing", "moderate"]
    assert MINIMUM_PER_SKILL == 9


def test_short_skills_are_reported(db):
    short = dict(skills_below_target(db))
    assert short["Docker"] == 6
    assert short["Python"] == 9
