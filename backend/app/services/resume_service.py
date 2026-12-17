"""Compare a pasted resume with one job, by the names of skills only.

No AI, and nothing is stored or logged. Naming a skill in a resume proves nothing,
so it never becomes evidence.
"""

from sqlalchemy.orm import Session

from app.services.intelligence_service import get_skill_snapshots
from app.services.readiness import skill_status
from app.services.requirement_service import build_gap_report
from app.services.skill_matching import match_skills


def check_resume(db: Session, user_id: int, opportunity_id: int, text: str) -> dict:
    """Return every skill the job needs or the resume names, and what is proven."""
    report = build_gap_report(db, user_id, opportunity_id)
    in_resume = match_skills(db, text)
    needed: dict[int, dict] = {}
    for item in report["items"]:
        is_alternative = item["skill_match"] == "any" and len(item["skills"]) > 1
        for skill in item["skills"]:
            row = needed.setdefault(
                skill["skill_id"],
                {"importance": item["importance"], "is_alternative": is_alternative},
            )
            # The strictest requirement decides.
            if item["importance"] == "required":
                row["importance"] = "required"
            row["is_alternative"] &= is_alternative

    others = [skill_id for skill_id in in_resume if skill_id not in needed]
    snapshots = get_skill_snapshots(db, user_id, [*needed, *others])
    skills = [
        {
            "skill_id": skill_id,
            "skill_name": snapshots[skill_id]["skill_name"],
            "in_resume": skill_id in in_resume,
            "importance": None,
            "is_alternative": False,
            "status": skill_status(snapshots[skill_id]["proficiency_band"]),
            **needed.get(skill_id, {}),
        }
        for skill_id in [*needed, *others]
    ]
    skills.sort(key=lambda row: ("required", "preferred", None).index(row["importance"]))
    return {
        "skills": skills,
        "uncovered_requirements": [
            item["text"] for item in report["items"] if not item["skills"]
        ],
    }
