"""Deterministic gap and readiness rules. Pure functions: no database, no LLMs.

Readiness describes evidence about the student. It is not, and must never be
shown as, a chance of being selected.
"""

from collections.abc import Iterable
from dataclasses import dataclass

MET = "met"
GAP = "gap"
UNVERIFIED = "unverified"
UNMAPPED = "unmapped"

IMPORTANCE_WEIGHTS = {"required": 2, "preferred": 1}

# Below this share of the job, a readiness figure would say more about which
# skills happened to be tested than about the student.
MIN_COVERAGE_FOR_READINESS = 50.0

_STATUS_BY_BAND = {
    "strong": MET,
    "moderate": MET,
    "developing": GAP,
    "needs_improvement": GAP,
}


def skill_status(proficiency_band: str) -> str:
    """Classify one skill. Anything without enough evidence is unverified."""
    return _STATUS_BY_BAND.get(proficiency_band, UNVERIFIED)


def requirement_status(skill_statuses: Iterable[str], skill_match: str) -> str:
    """Combine the mapped skills' statuses into the requirement's status."""
    statuses = set(skill_statuses)
    if not statuses:
        return UNMAPPED
    # "any": one met skill is enough. "all": one gap is enough to fall short.
    decisive = (
        (MET, UNVERIFIED, GAP) if skill_match == "any" else (GAP, UNVERIFIED, MET)
    )
    return next(status for status in decisive if status in statuses)


# What is known about a job as a whole, worst news first.
NO_REQUIREMENTS = "no_requirements"
HAS_GAPS = "has_gaps"
NOT_ENOUGH_EVIDENCE = "not_enough_evidence"
NOT_FULLY_COVERED = "not_fully_covered"
VERIFIED_READY = "verified_ready"


def job_state(counted_statuses: Iterable[str], has_requirements: bool) -> str:
    """Say what the evidence supports about a whole job.

    `counted_statuses` leaves out qualifications, which no assessment can judge.
    Only a job whose every other requirement is met is verified as ready. Having
    nothing left to study or assess is not the same thing.
    """
    if not has_requirements:
        return NO_REQUIREMENTS
    statuses = set(counted_statuses)
    if GAP in statuses:
        return HAS_GAPS
    if UNVERIFIED in statuses:
        return NOT_ENOUGH_EVIDENCE
    if UNMAPPED in statuses or not statuses:
        return NOT_FULLY_COVERED
    return VERIFIED_READY


@dataclass(frozen=True)
class Requirement:
    """One confirmed requirement, with the status of each linked skill."""

    id: int
    importance: str
    skill_match: str
    skill_statuses: dict[int, str]


def count_separately(requirements: Iterable[Requirement]) -> list[tuple[str, str]]:
    """Return `(importance, status)` for everything that a job asks for, once each.

    "Python, FastAPI and Docker" in one requirement counts like three requirements,
    so writing skills together can never change readiness. A skill that is named
    twice counts once, as required if any of them says so.
    """
    found: dict[object, tuple[str, str]] = {}

    def add(key: object, importance: str, status: str) -> None:
        if key not in found or importance == "required":
            found[key] = (importance, status)

    for item in requirements:
        skills = item.skill_statuses
        if item.skill_match == "any" and len(skills) > 1:
            status = requirement_status(skills.values(), "any")
            add(frozenset(skills), item.importance, status)
        elif skills:
            for skill_id, status in skills.items():
                add(skill_id, item.importance, status)
        else:
            add(f"requirement {item.id}", item.importance, UNMAPPED)
    return list(found.values())


@dataclass(frozen=True)
class Readiness:
    """How much of a job is verified, and how much of that is met."""

    coverage_percentage: float | None
    readiness_percentage: float | None


def compute_readiness(requirements: Iterable[tuple[str, str]]) -> Readiness:
    """Calculate readiness from `(importance, status)` pairs.

    coverage  = verified weight / total weight, where verified is met or gap
    readiness = met weight / verified weight

    Unverified and unmapped requirements lower coverage, never readiness.
    """
    weights = {MET: 0, GAP: 0, UNVERIFIED: 0, UNMAPPED: 0}
    for importance, status in requirements:
        weights[status] += IMPORTANCE_WEIGHTS[importance]

    total = sum(weights.values())
    if not total:
        return Readiness(None, None)
    verified = weights[MET] + weights[GAP]
    coverage = verified / total * 100
    return Readiness(
        coverage_percentage=round(coverage, 1),
        readiness_percentage=(
            round(weights[MET] / verified * 100, 1)
            if verified and coverage >= MIN_COVERAGE_FOR_READINESS
            else None
        ),
    )
