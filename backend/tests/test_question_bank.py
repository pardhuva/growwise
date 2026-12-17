from collections import Counter

import pytest

from app.db.question_bank import MORE_QUESTIONS
from app.db.seed_assessment_catalog import QUESTIONS, SKILLS, TOPICS
from app.services.assessment_service import _is_answer_correct
from app.services.scoring import DEFAULT_POLICY, compute_evidence_units

ALL_QUESTIONS = [*QUESTIONS, *MORE_QUESTIONS]


@pytest.mark.parametrize("slug", [skill["slug"] for skill in SKILLS])
def test_every_skill_can_reach_strong_after_a_retake(slug: str):
    questions = [q for q in ALL_QUESTIONS if q["skill_slug"] == slug]
    per_difficulty = Counter(q["difficulty"] for q in questions)
    assert all(
        per_difficulty[level] >= 2 for level in ("beginner", "intermediate", "advanced")
    )
    # A first assessment and a retake, each with enough new questions for a level.
    assert len(questions) >= 2 * DEFAULT_POLICY.min_questions_for_band
    units = compute_evidence_units([q["difficulty"] for q in questions])
    assert units >= DEFAULT_POLICY.min_units_for_strong


def test_questions_are_well_formed():
    topics = {(skill, topic) for skill, topic, _ in TOPICS}
    assert len({q["prompt"] for q in ALL_QUESTIONS}) == len(ALL_QUESTIONS)
    for question in ALL_QUESTIONS:
        assert (question["skill_slug"], question["topic_slug"]) in topics
        assert question["explanation"]
        if question["question_type"] == "mcq":
            assert [o["key"] for o in question["options"]] == list("ABCD")
            assert len({o["text"] for o in question["options"]}) == 4
            assert question["correct_answer"] in "ABCD"
        else:
            for answer in (question["correct_answer"], *(question["accepted_answers"] or ())):
                assert _is_answer_correct(
                    "objective",
                    f" {answer.upper()} ",
                    question["correct_answer"],
                    question["accepted_answers"],
                )


def test_new_questions_do_not_reward_guessing_by_position_or_length():
    choices = [q for q in MORE_QUESTIONS if q["question_type"] == "mcq"]
    letters = Counter(q["correct_answer"] for q in choices)
    assert all(letters[key] >= len(choices) * 0.15 for key in "ABCD")

    longest = sum(
        max(q["options"], key=lambda o: len(o["text"]))["key"] == q["correct_answer"]
        for q in choices
    )
    assert longest <= len(choices) * 0.35
