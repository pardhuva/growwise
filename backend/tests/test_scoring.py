"""Pure tests for the evidence-unit, band and confidence calculations."""

from datetime import datetime, timedelta, timezone

import pytest

from app.services.scoring import (
    ScoringPolicy,
    classify_proficiency_band,
    compute_confidence,
    compute_evidence_units,
    is_provisional,
)

NOW = datetime(2026, 12, 15, tzinfo=timezone.utc)


def _confidence(difficulties: list[str], sessions: int = 2) -> float:
    return compute_confidence(
        sessions, compute_evidence_units(difficulties), NOW, now=NOW
    )[0]


def test_evidence_units_sum_difficulty_weights():
    units = compute_evidence_units(["beginner", "intermediate", "advanced"])

    assert units == pytest.approx(0.6 + 0.8 + 1.0)


@pytest.mark.parametrize("difficulty", [None, "", "expert"])
def test_unknown_difficulty_gets_the_lowest_weight(difficulty):
    assert compute_evidence_units([difficulty]) == compute_evidence_units(["beginner"])


def test_confidence_increases_with_difficulty_for_the_same_count():
    easy, medium, hard = (
        _confidence([level] * 3) for level in ("beginner", "intermediate", "advanced")
    )

    assert (easy, medium, hard) == (0.3, 0.4, 0.5)


@pytest.mark.parametrize("count", range(1, 13))
@pytest.mark.parametrize("difficulty", ["beginner", "intermediate", "advanced"])
def test_difficulty_only_ever_discounts_confidence(count: int, difficulty: str):
    """No question is worth more than one sixth, so hard ones cannot inflate it."""
    assert _confidence([difficulty] * count) <= round(min(count / 6, 1.0), 2)


def test_one_session_is_capped_however_hard_the_questions():
    assert _confidence(["advanced"] * 20, sessions=1) == 0.65


def test_three_questions_never_reach_high_confidence():
    score, level = compute_confidence(3, compute_evidence_units(["advanced"] * 3), NOW, now=NOW)

    assert score == 0.5
    assert level == "medium"


def test_old_evidence_lowers_confidence():
    units = compute_evidence_units(["advanced"] * 6)
    ages = [
        compute_confidence(2, units, NOW - timedelta(days=days), now=NOW)[0]
        for days in (0, 20, 45)
    ]

    assert ages == [1.0, 0.85, 0.65]


@pytest.mark.parametrize(
    ("difficulty", "enough"),
    [("beginner", 8), ("intermediate", 6), ("advanced", 5)],
)
def test_strong_needs_more_questions_when_they_are_easier(difficulty: str, enough: int):
    def band(count: int) -> str:
        return classify_proficiency_band(
            100.0, count, compute_evidence_units([difficulty] * count)
        )

    assert band(3) == "moderate"
    assert band(enough - 1) == "moderate"
    assert band(enough) == "strong"


def test_band_is_provisional_until_strong_is_reachable():
    assert is_provisional("moderate", 3.0)
    assert not is_provisional("moderate", 4.5)
    assert not is_provisional("insufficient_evidence", 1.0)


def test_weights_and_thresholds_can_be_configured():
    policy = ScoringPolicy(
        difficulty_weights={"beginner": 0.5, "advanced": 1.0},
        units_for_full_confidence=10.0,
    )

    units = compute_evidence_units(["beginner", "advanced"], policy)

    assert units == 1.5
    assert compute_confidence(2, units, NOW, now=NOW, policy=policy)[0] == 0.15


@pytest.mark.parametrize(
    "settings",
    [
        {"difficulty_weights": {}},
        {"difficulty_weights": {"advanced": 1.5}},
        {"difficulty_weights": {"beginner": 0}},
        {"min_questions_for_band": 0},
        {"min_units_for_strong": 3.0},
        {"units_for_full_confidence": 0},
        {"single_session_confidence_cap": 1.2},
    ],
)
def test_unsafe_policies_are_rejected(settings: dict):
    with pytest.raises(ValueError):
        ScoringPolicy(**settings)
