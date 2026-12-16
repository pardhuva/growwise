"""The audit must describe the questions students actually get."""

import json

from app.db.question_bank import MORE_QUESTIONS
from app.services.assessment_service import _is_answer_correct
from evaluation.question_audit import build


def test_audit_covers_every_question_as_it_is_now():
    """Fails when a question changes, so that its evidence is checked again."""
    evidence = json.loads(build.EVIDENCE.read_text("utf-8"))
    assert [item["fingerprint"] for item in evidence.values()] == [
        build.fingerprint(question) for question in MORE_QUESTIONS
    ]
    assert build.DOCUMENT.read_text("utf-8") == build.render(evidence)


def test_every_listed_answer_is_graded_as_correct():
    for question in MORE_QUESTIONS:
        if question["question_type"] != "objective":
            continue
        key, accepted = question["correct_answer"], question["accepted_answers"]
        for answer in (key, *accepted, f" {key.upper()} "):
            assert _is_answer_correct("objective", answer, key, accepted), answer
        assert not _is_answer_correct(
            "objective", "something else", key, accepted
        )
