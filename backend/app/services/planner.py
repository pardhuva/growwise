"""Deterministic study planning. Pure functions: no database, no LLMs.

The plan covers only proven gaps. A skill without enough evidence is never
planned as if the student did not know it: it is assessed first.
"""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, timedelta

DEFAULT_DAILY_MINUTES = 60

# Our own estimates of the study a skill needs, not measured values.
STUDY_MINUTES_BY_BAND = {"needs_improvement": 600, "developing": 360}


@dataclass(frozen=True)
class SkillGap:
    skill_id: int
    skill_name: str
    importance: str
    band: str
    score: float | None


@dataclass(frozen=True)
class PlanStep:
    gap: SkillGap
    minutes: int
    starts_on: date
    ends_on: date
    # False when it ends after the last day before the deadline.
    fits: bool


@dataclass(frozen=True)
class StudyPlan:
    steps: list[PlanStep]
    needed_minutes: int
    # None without a deadline.
    available_minutes: int | None


def rank_gaps(gaps: Iterable[SkillGap]) -> list[SkillGap]:
    """Required skills first, then the weakest. Names make the order stable."""
    return sorted(
        gaps,
        key=lambda gap: (
            gap.importance != "required",
            gap.score if gap.score is not None else 0.0,
            gap.skill_name,
        ),
    )


def build_plan(
    gaps: Iterable[SkillGap],
    *,
    today: date,
    deadline: date | None,
    daily_minutes: int,
) -> StudyPlan:
    """Place the gaps one after another, starting today.

    Study can happen every day up to the day before the deadline, or on the day
    itself when it is today. A passed deadline leaves no time at all.
    """
    available = None
    if deadline is not None:
        days_left = (deadline - today).days
        study_days = max(days_left, 1) if days_left >= 0 else 0
        available = study_days * daily_minutes

    steps = []
    used = 0
    for gap in rank_gaps(gaps):
        minutes = STUDY_MINUTES_BY_BAND[gap.band]
        end = used + minutes
        steps.append(
            PlanStep(
                gap=gap,
                minutes=minutes,
                starts_on=today + timedelta(days=used // daily_minutes),
                ends_on=today + timedelta(days=(end - 1) // daily_minutes),
                fits=available is None or end <= available,
            )
        )
        used = end
    return StudyPlan(steps, used, available)
