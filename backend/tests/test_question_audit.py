"""The audit must describe the questions students actually get."""

import json
import re

import pytest

from app.services.assessment_service import _is_answer_correct
from evaluation.question_audit import build
from evaluation.question_audit.review import CONCERNS, TYPED


def test_audit_covers_every_question_as_it_is_now():
    """Fails when a question changes, so that its evidence is checked again."""
    evidence = json.loads(build.EVIDENCE.read_text("utf-8"))
    assert {key: item["fingerprint"] for key, item in evidence.items()} == {
        key: build.fingerprint(question)
        for key, question in build.ALL_QUESTIONS.items()
    }
    assert build.DOCUMENT.read_text("utf-8") == build.render(evidence)


def test_every_listed_answer_is_graded_as_correct():
    for question in build.ALL_QUESTIONS.values():
        if question["question_type"] != "objective":
            continue
        key, accepted = question["correct_answer"], question["accepted_answers"]
        for answer in (key, *(accepted or ()), f" {key.upper()} "):
            assert _is_answer_correct("objective", answer, key, accepted), answer
        assert not _is_answer_correct(
            "objective", "something else", key, accepted
        )


REFUSED = [
    (key, answer)
    for key, concerns in CONCERNS.items()
    for kind, note in concerns
    if kind == TYPED
    for answer in re.findall(r"`([^`]+)`", note)
]


@pytest.mark.parametrize("key,answer", REFUSED)
def test_typed_answers_reported_as_refused_really_are(key: str, answer: str):
    question = build.ALL_QUESTIONS[key]
    assert not _is_answer_correct(
        "objective", answer, question["correct_answer"], question["accepted_answers"]
    )
