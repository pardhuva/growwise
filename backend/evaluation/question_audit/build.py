"""Write QUESTION_AUDIT.md from the question bank, the evidence and the review.

    python -m evaluation.question_audit.build ran.json sources.json

`ran.json` holds the merged output of the `checks_*` scripts, and `sources.json`
the output of `check_sources.py`. Without arguments, only the document is
written again from the saved evidence.
"""

import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

from app.db.question_bank import MORE_QUESTIONS
from app.db.seed_assessment_catalog import QUESTIONS
from evaluation.question_audit.review import concerns_for

FOLDER = Path(__file__).parent
EVIDENCE = FOLDER / "evidence.json"
DOCUMENT = FOLDER.parents[2] / "QUESTION_AUDIT.md"

ALL_QUESTIONS: dict[str, dict] = {
    **{f"O{n}": question for n, question in enumerate(QUESTIONS, 1)},
    **{str(n): question for n, question in enumerate(MORE_QUESTIONS, 1)},
}

LABELS = {
    "ran": "Run as code",
    "source": "Found in documentation",
    "none": "No evidence",
}


def fingerprint(question: dict) -> str:
    """Change whenever anything a student or grader sees changes."""
    text = json.dumps(question, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(text.encode()).hexdigest()[:16]


def collect(ran: dict, sources: dict) -> dict:
    evidence = {}
    for key, question in ALL_QUESTIONS.items():
        if key in ran:
            if ran[key] is not True:
                raise SystemExit(f"Question {key}: the code disagrees with the key")
            kind, where = "ran", None
        elif sources.get(key):
            kind, where = "source", sources[key]
        else:
            kind, where = "none", None
        evidence[key] = {
            "fingerprint": fingerprint(question),
            "kind": kind,
            "where": where,
        }
    return evidence


def needs_review(key: str, evidence: dict) -> bool:
    return evidence[key]["kind"] == "none" or bool(
        concerns_for(key, ALL_QUESTIONS[key])
    )


def _answer(question: dict) -> str:
    if question["options"] is None:
        others = ", ".join(f"`{a}`" for a in question["accepted_answers"] or ())
        return (
            f"**Answer:** {question['correct_answer']}\n\n"
            f"**Also accepted:** {others or 'nothing else'}"
        )
    lines = []
    for option in question["options"]:
        right = option["key"] == question["correct_answer"]
        lines.append(f"- [{'x' if right else ' '}] {option['text']}")
    return "\n".join(lines)


def _describe(key: str, item: dict) -> list[str]:
    question = ALL_QUESTIONS[key]
    where = f": <{item['where']}>" if item["where"] else ""
    lines = [
        "",
        f"### {key}. {question['prompt']}",
        "",
        f"*{question['skill_slug']}, {question['topic_slug']}, "
        f"{question['difficulty']}* · {LABELS[item['kind']]}{where}",
        "",
    ]
    concerns = concerns_for(key, question)
    if concerns:
        lines += [*(f"- **{kind}:** {note}" for kind, note in concerns), ""]
    return [
        *lines,
        _answer(question),
        "",
        f"**Explanation shown:** {question['explanation']}",
    ]


def render(evidence: dict) -> str:
    review = [key for key in ALL_QUESTIONS if needs_review(key, evidence)]
    verified = [key for key in ALL_QUESTIONS if key not in review]
    kinds = Counter(item["kind"] for item in evidence.values())
    concerns = Counter(
        kind
        for key, question in ALL_QUESTIONS.items()
        for kind in {kind for kind, _ in concerns_for(key, question)}
    )
    original = sum(key.startswith("O") for key in review)
    parts = [
        f"# Audit of all {len(ALL_QUESTIONS)} questions",
        "",
        "Generated from the question bank, the evidence for each answer and a full "
        "reading of every question on 2026-12-16. Ids starting with O are the "
        f"{len(QUESTIONS)} original questions in "
        "`backend/app/db/seed_assessment_catalog.py`. The others are the "
        f"{len(MORE_QUESTIONS)} in `backend/app/db/question_bank.py`.",
        "",
        "**An AI model did the reading. No person has reviewed the questions yet.** "
        "No question or answer key was changed because of this audit.",
        "",
        "| Result | Questions |",
        "|---|---|",
        f"| **Verified:** evidence for the answer, and no concern found | {len(verified)} |",
        f"| **Needs a person's decision** | {len(review)} "
        f"({original} original, {len(review) - original} added) |",
        "",
        "| Evidence for the answer | Questions |",
        "|---|---|",
        *(f"| {label} | {kinds[kind]} |" for kind, label in LABELS.items()),
        "",
        "No question marks a wrong option as right, but the marked answer of O24 is "
        "only partly accurate. Most concerns are about how well a question measures a "
        "student:",
        "",
        "| Concern | Questions |",
        "|---|---|",
        *(f"| {kind} | {count} |" for kind, count in concerns.most_common()),
        "",
        "**What the evidence means**",
        "",
        "- **Run as code:** a script performed the situation and got the marked answer.",
        "- **Found in documentation:** the linked page contains a statement that "
        "supports the answer. It is still worth reading.",
        "",
        "**How to review:** for each question in the first list, decide whether to keep "
        "it, reword it or retire it, and note its id. Students always see the options "
        "in a shuffled order. `[x]` marks the keyed answer.",
        "",
        "## Needs a person's decision",
    ]
    for key in review:
        parts += _describe(key, evidence[key])
    parts += ["", "## Verified"]
    for key in verified:
        parts += _describe(key, evidence[key])
    return "\n".join(parts) + "\n"


def main() -> None:
    if len(sys.argv) == 3:
        ran, sources = (
            json.loads(Path(name).read_text("utf-8")) for name in sys.argv[1:]
        )
        EVIDENCE.write_text(json.dumps(collect(ran, sources), indent=1) + "\n", "utf-8")
    DOCUMENT.write_text(render(json.loads(EVIDENCE.read_text("utf-8"))), "utf-8")


if __name__ == "__main__":
    main()
