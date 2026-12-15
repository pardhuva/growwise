"""Deterministic scoring rules. Pure functions: no database access, no LLMs.

Evidence units measure how much is known about a student, not how well they did.
Each distinct answered question adds its difficulty weight, right or wrong.
"""

from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from datetime import datetime, timezone
from types import MappingProxyType

UNTESTED = "untested"
INSUFFICIENT_EVIDENCE = "insufficient_evidence"


def _default_difficulty_weights() -> Mapping[str, float]:
    return MappingProxyType({"beginner": 0.6, "intermediate": 0.8, "advanced": 1.0})


@dataclass(frozen=True)
class ScoringPolicy:
    """Every tunable evidence number, kept in one place for calibration."""

    # Weights are capped at 1.0, so difficulty can only discount easy evidence.
    difficulty_weights: Mapping[str, float] = field(
        default_factory=_default_difficulty_weights
    )
    min_questions_for_band: int = 3
    min_units_for_strong: float = 4.5
    units_for_full_confidence: float = 6.0
    single_session_confidence_cap: float = 0.65

    def __post_init__(self) -> None:
        if not self.difficulty_weights or any(
            not 0 < weight <= 1 for weight in self.difficulty_weights.values()
        ):
            raise ValueError("Difficulty weights must be above 0 and at most 1.")
        if self.min_questions_for_band < 1:
            raise ValueError("min_questions_for_band must be at least 1.")
        if self.min_units_for_strong <= self.min_questions_for_band:
            raise ValueError(
                "min_units_for_strong must exceed min_questions_for_band, so the "
                "minimum number of questions can never establish strong proficiency."
            )
        if self.units_for_full_confidence <= 0:
            raise ValueError("units_for_full_confidence must be positive.")
        if not 0 < self.single_session_confidence_cap <= 1:
            raise ValueError("single_session_confidence_cap must be in (0, 1].")

    def weight_for(self, difficulty: str | None) -> float:
        """Return a difficulty's weight; unknown difficulties get the lowest."""
        return self.difficulty_weights.get(
            difficulty or "", min(self.difficulty_weights.values())
        )


DEFAULT_POLICY = ScoringPolicy()


def ensure_utc(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def compute_evidence_units(
    difficulties: Iterable[str | None],
    policy: ScoringPolicy = DEFAULT_POLICY,
) -> float:
    """Sum the difficulty weights of distinct answered questions."""
    return round(sum(policy.weight_for(d) for d in difficulties), 4)


def classify_proficiency_band(
    score_percentage: float | None,
    question_count: int,
    evidence_units: float,
    policy: ScoringPolicy = DEFAULT_POLICY,
) -> str:
    """Classify a score, limited by how much evidence supports it."""
    if score_percentage is None or question_count <= 0:
        return UNTESTED
    if question_count < policy.min_questions_for_band:
        return INSUFFICIENT_EVIDENCE
    if score_percentage >= 85.0 and evidence_units >= policy.min_units_for_strong:
        return "strong"
    if score_percentage >= 70.0:
        return "moderate"
    if score_percentage >= 50.0:
        return "developing"
    return "needs_improvement"


def has_band(band: str) -> bool:
    """Return whether there is enough evidence to show a band and percentage."""
    return band not in {UNTESTED, INSUFFICIENT_EVIDENCE}


def is_provisional(
    band: str,
    evidence_units: float,
    policy: ScoringPolicy = DEFAULT_POLICY,
) -> bool:
    """Return whether a shown band rests on too little evidence to reach strong."""
    return has_band(band) and evidence_units < policy.min_units_for_strong


def compute_freshness_status(
    last_assessed_at: datetime | None,
    now: datetime | None = None,
) -> str:
    """Compute evidence freshness dynamically at read time."""
    assessed = ensure_utc(last_assessed_at)
    if assessed is None:
        return UNTESTED
    ref_now = ensure_utc(now) or datetime.now(timezone.utc)
    age_days = max(0, (ref_now - assessed).days)
    if age_days <= 14:
        return "fresh"
    if age_days <= 30:
        return "aging"
    return "stale"


def compute_confidence(
    session_count: int,
    evidence_units: float,
    last_assessed_at: datetime | None,
    now: datetime | None = None,
    policy: ScoringPolicy = DEFAULT_POLICY,
) -> tuple[float, str]:
    """Compute the freshness-adjusted confidence score (0.0-1.0) and level.

    confidence = min(evidence_units / units_for_full_confidence, 1) * freshness

    Evidence from a single session is capped before freshness is applied. This is
    the source of truth for current confidence: the values stored on
    `StudentSkillState` are snapshots from its last update.
    """
    if session_count <= 0 or evidence_units <= 0:
        return 0.0, "low"

    raw = min(evidence_units / policy.units_for_full_confidence, 1.0)
    if session_count < 2:
        raw = min(raw, policy.single_session_confidence_cap)

    multiplier = {"fresh": 1.0, "aging": 0.85, "stale": 0.65, UNTESTED: 0.0}[
        compute_freshness_status(last_assessed_at, now=now)
    ]
    score = round(raw * multiplier, 2)
    if score >= 0.75:
        return score, "high"
    if score >= 0.40:
        return score, "medium"
    return score, "low"
