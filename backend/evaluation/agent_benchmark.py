"""Measure the Interview and Learning Agents on made-up cases with the real model.

Run from `backend` with Ollama running:

    python -m evaluation.agent_benchmark dev
    python -m evaluation.agent_benchmark test --parts generation,overlap,tutor

Use `dev` while changing a prompt or a limit, and `test` only for the final version.
The two sets have different topics and questions. `--save` writes every output to a
file, because whether a text is true must be judged by a person. The cases are private,
so that they can be used again. To run this, write your own `agent_cases_<split>.json`.
"""

import argparse
import json
import os
from collections import Counter
from datetime import datetime, timezone
from itertools import combinations
from pathlib import Path
from time import monotonic

# No database is used, but the settings ask for an address.
os.environ["DATABASE_URL"] = "sqlite://"

from app.db import seed_assessment_catalog as catalog  # noqa: E402
from app.services.agents import interview, learning  # noqa: E402
from app.services.agents.contracts import (  # noqa: E402
    InterviewRequest,
    LearningRequest,
    LearningTurn,
    Skill,
    Source,
    TutorNote,
)
from app.services.agents.model import AgentError, AgentModel  # noqa: E402
from app.services.llm_provider import OllamaProvider  # noqa: E402
from app.services.llm_service import LLMService  # noqa: E402
from app.services.ollama_client import get_ollama_client  # noqa: E402

FOLDER = Path(__file__).parent
JOB = "Backend Intern"
# Earlier questions only decide which angle comes next.
EARLIER = ["Which project are you most proud of?", "Where do you want to work?"]


def load_cases(split: str) -> dict:
    path = FOLDER / f"agent_cases_{split}.json"
    return json.loads(path.read_text(encoding="utf-8"))


class RecordingProvider(OllamaProvider):
    """Passes everything on unchanged, and keeps what the model wrote.

    Without this, the text of a rejected try would be lost.
    """

    def __init__(self) -> None:
        super().__init__(client=get_ollama_client())
        REPLIES.clear()

    def chat(self, **options):
        settings = ("temperature", "max_tokens", "timeout_seconds")
        reply = {
            "at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "settings": {name: options.get(name) for name in settings},
        }
        REPLIES.append(reply)
        try:
            result = super().chat(**options)
        except Exception as exc:
            reply["error"] = type(exc).__name__
            raise
        reply["model"] = result.model
        reply["stopped"] = result.done_reason
        reply["text"] = result.content
        return result


# What the model wrote for the current case.
REPLIES: list[dict] = []


def new_model() -> AgentModel:
    """A fresh model for each case, with the limits of one student request."""
    service = LLMService(primary_provider=RecordingProvider())
    return AgentModel(service, max_calls=50, seconds=180)


def describe_failure(code: str, replies: list[dict]) -> str:
    """Tell broken replies apart from replies that the agent's checks refused."""
    if code != "invalid_output":
        return f"generation failure: {code}"
    for reply in replies:
        try:
            written = json.loads(reply.get("text", ""))
        except ValueError:
            continue
        if isinstance(written, dict) and written.get("question"):
            return "validation rejection"
    return "generation failure: malformed reply"


def describe_skill(slug: str, topic: str | None = None) -> Skill:
    found = next(skill for skill in catalog.SKILLS if skill["slug"] == slug)
    topics = [name for skill, _, name in catalog.TOPICS if skill == slug]
    return Skill(
        skill_id=1,
        name=found["name"],
        about=found["description"],
        status="gap",
        # The asked topic first, as for a student with recent mistakes in it.
        topics=sorted(topics, key=lambda name: name != topic),
        needed_for=[found["name"]],
    )


def read_notes(skill: Skill, explanations: list[str]) -> list[Source]:
    """The same notes as `context.read_sources` gives."""
    about = f"{skill.about} Topics: {', '.join(skill.topics)}."
    return [Source(title=f"About {skill.name}", text=about)] + [
        Source(title="From a question you answered", text=text) for text in explanations
    ]


def read_tutor_notes(skill: Skill, explanations: list[str]) -> list[TutorNote]:
    """The notes as the tutor gets them. These made-up ones have no question."""
    return [
        TutorNote(
            title="Note",
            question=f"What should I know about {skill.name}?",
            answer=text.rstrip("."),
            text="",
        )
        for text in explanations
    ]


def rate(part: int, whole: int) -> str:
    return f"{part} of {whole}" + (f" ({part / whole:.0%})" if whole else "")


def measure_generation(cases: list[dict], repeats: int) -> tuple[dict, list[dict]]:
    """How often a question is refused, and how many tries the others needed."""
    outputs = []
    for place, case in enumerate(cases * repeats):
        skill = describe_skill(case["skill"], case["topic"])
        request = InterviewRequest(
            job_title=JOB,
            skill=skill,
            topic=case["topic"],
            notes=read_notes(skill, []),
            asked=EARLIER[: case["angle"]],
        )
        started = monotonic()
        try:
            written = interview.ask(request, new_model())
            found = {"question": written.question, "key_points": written.key_points}
        except AgentError as exc:
            found = {
                "error": exc.code,
                "failure": describe_failure(exc.code, REPLIES),
            }
        seconds = round(monotonic() - started, 1)
        number, attempt = place % len(cases) + 1, place // len(cases) + 1
        outputs.append(
            {
                "id": f"generation-{number}",
                "attempt": attempt,
                **case,
                **found,
                "seconds": seconds,
                "replies": [*REPLIES],
            }
        )
        print(".", end="", flush=True)
    print()
    accepted = [item for item in outputs if "question" in item]
    seconds = sorted(item["seconds"] for item in outputs)
    return {
        "rejected": rate(len(outputs) - len(accepted), len(outputs)),
        "rejected_by_level": dict(
            Counter(item["level"] for item in outputs if "error" in item)
        ),
        "typical_seconds": seconds[len(seconds) // 2],
        "slowest_seconds": seconds[-1],
    }, outputs


def measure_overlap(pairs: list[dict]) -> tuple[dict, list[dict]]:
    """Whether duplicate key points are noticed, on pairs labelled by hand."""
    outputs = [
        {
            **pair,
            "judged_same": interview.is_same_point(
                pair["question"], pair["a"], pair["b"], new_model()
            ),
        }
        for pair in pairs
    ]
    return count_mistakes([(p["same"], p["judged_same"]) for p in outputs]), outputs


def count_mistakes(pairs: list[tuple[bool, bool]]) -> dict[str, int]:
    """Count (expected, judged) pairs. False alarms and misses stay separate."""
    return {
        "cases": len(pairs),
        "right": sum(expected == judged for expected, judged in pairs),
        "found": sum(expected and judged for expected, judged in pairs),
        "missed": sum(expected and not judged for expected, judged in pairs),
        "false_alarms": sum(judged and not expected for expected, judged in pairs),
    }


def measure_tutor(cases: list[dict]) -> tuple[dict, list[dict]]:
    """Whether the tutor refuses, answers from the notes, or says it does not."""
    outputs = []
    for number, case in enumerate(cases, 1):
        skill = describe_skill(case["skill"])
        started = monotonic()
        request = LearningRequest(
            skill=skill,
            job_title=JOB,
            sources=read_notes(skill, []),
            notes=read_tutor_notes(skill, case["notes"]),
            question=case["question"],
            earlier=[LearningTurn(**turn) for turn in case.get("earlier", [])],
        )
        try:
            lesson = learning.run(request, new_model())
            # Versions before learning-3 had no basis, and never refused.
            found = {
                "basis": getattr(lesson, "basis", None),
                "explanation": lesson.explanation,
            }
        except AgentError as exc:
            # No answer is not the same as a refusal.
            found = {"basis": f"error: {exc.code}", "explanation": None}
        seconds = round(monotonic() - started, 1)
        outputs.append(
            {
                "id": f"tutor-{number}",
                "attempt": 1,
                **case,
                **found,
                "seconds": seconds,
                "replies": [*REPLIES],
            }
        )
        print(".", end="", flush=True)
    print()
    by_kind = {}
    for kind in dict.fromkeys(case["kind"] for case in cases):
        by_kind[kind] = dict(
            Counter(str(item["basis"]) for item in outputs if item["kind"] == kind)
        )
    return {
        "refusals": count_mistakes(
            [(i["expect"] == "refuse", i["basis"] == "refused") for i in outputs]
        ),
        "basis_by_kind": by_kind,
    }, outputs


def measure_topic(cases: list[dict]) -> tuple[dict, list[dict]]:
    """Only whether the tutor accepts a question. Used for tuning."""
    outputs = []
    for case in cases:
        skill = describe_skill(case["skill"])
        before = case["earlier"]
        request = LearningRequest(
            skill=skill,
            job_title=JOB,
            sources=read_notes(skill, []),
            question=case["question"],
            earlier=[LearningTurn(question=before, answer="-")] if before else [],
        )
        refused = not learning.is_about_skill(request, new_model())
        outputs.append({**case, "refused": refused})
    return count_mistakes([(c["refuse"], c["refused"]) for c in outputs]), outputs


def count_similar_points(outputs: list[dict]) -> str:
    """Count accepted questions whose points mostly repeat words. A rough sign only."""
    accepted = [item["key_points"] for item in outputs if "key_points" in item]
    similar = sum(
        any(
            max(interview.shared_words(a, b), interview.shared_words(b, a)) > 0.5
            for a, b in combinations(points, 2)
        )
        for points in accepted
    )
    return rate(similar, len(accepted))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("split", choices=["dev", "test"])
    parser.add_argument("--parts", default="generation,overlap,tutor")
    parser.add_argument("--repeats", type=int, default=2)
    parser.add_argument("--save", type=Path)
    options = parser.parse_args()

    cases, report, saved = load_cases(options.split), {}, {}
    parts = options.parts.split(",")
    if "generation" in parts:
        report["generation"], saved["generation"] = measure_generation(
            cases["generation"], options.repeats
        )
        report["generation"]["accepted_with_similar_points"] = count_similar_points(
            saved["generation"]
        )
    if "overlap" in parts:
        report["overlap"], saved["overlap"] = measure_overlap(cases["overlap"])
    if "topic" in cases and "tutor" in parts:
        report["topic"], saved["topic"] = measure_topic(cases["topic"])
    if "tutor" in parts:
        report["tutor"], saved["tutor"] = measure_tutor(cases["tutor"])
    print(json.dumps(report, indent=2))
    print(f"prompts {interview.VERSION}, {learning.VERSION}")
    if options.save:
        options.save.write_text(
            json.dumps(saved, indent=1, ensure_ascii=False), encoding="utf-8"
        )


if __name__ == "__main__":
    main()
