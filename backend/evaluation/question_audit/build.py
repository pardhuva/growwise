"""Write QUESTION_AUDIT.md from the question bank and the collected evidence.

    python -m evaluation.question_audit.build ran.json sources.json

`ran.json` holds the merged output of the three `checks_*` scripts, and
`sources.json` the output of `check_sources.py`. Without arguments, only the
document is written again from the saved evidence.
"""

import hashlib
import json
import sys
from pathlib import Path

from app.db.question_bank import MORE_QUESTIONS

FOLDER = Path(__file__).parent
EVIDENCE = FOLDER / "evidence.json"
DOCUMENT = FOLDER.parents[2] / "QUESTION_AUDIT.md"

LABELS = {
    "ran": "✅ Run as code",
    "source": "📄 Found in documentation",
    "none": "❓ Not verified",
}


def fingerprint(question: dict) -> str:
    """Change whenever anything a student or grader sees changes."""
    text = json.dumps(question, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(text.encode()).hexdigest()[:16]


def collect(ran: dict, sources: dict) -> dict:
    evidence = {}
    for number, question in enumerate(MORE_QUESTIONS, 1):
        key = str(number)
        if key in ran:
            if ran[key] is not True:
                raise SystemExit(f"Question {number}: the code disagrees with the key")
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


def _answer(question: dict) -> str:
    if question["options"] is None:
        others = ", ".join(f"`{a}`" for a in question["accepted_answers"])
        return f"**Answer:** {question['correct_answer']}\n\n**Also accepted:** {others}"
    lines = []
    for option in question["options"]:
        right = option["key"] == question["correct_answer"]
        lines.append(f"- [{'x' if right else ' '}] {option['text']}")
    return "\n".join(lines)


def render(evidence: dict) -> str:
    groups = {
        kind: [n for n, item in evidence.items() if item["kind"] == kind]
        for kind in LABELS
    }
    parts = [
        "# Audit of the 93 added questions",
        "",
        "These questions were written with AI help on 2026-12-16 and are in "
        "`backend/app/db/question_bank.py`. This file is generated from that bank. "
        "**No person has reviewed them yet.**",
        "",
        "| Evidence for the answer | Questions | Numbers |",
        "|---|---|---|",
        *(
            f"| {LABELS[kind]} | {len(numbers)} | {', '.join(numbers)} |"
            for kind, numbers in groups.items()
        ),
        "",
        "**What each one means**",
        "",
        "- **Run as code:** a script performed the situation and got the keyed answer. "
        "The strongest evidence.",
        "- **Found in documentation:** the linked page contains a statement that supports "
        "the answer. A script matched it and the AI judged that it fits, so it is worth "
        "reading the page.",
        "- **Not verified:** the answer rests on the AI's general knowledge only.",
        "",
        "**What was not checked:** the evidence covers the *right* answer. Whether every "
        "wrong option is clearly wrong, and whether the difficulty is fair, was judged only "
        "by the AI that wrote them.",
        "",
        "**How to review:** start with the unverified ones, then the documentation ones. "
        "For each, ask: is the marked answer right, could any other option also be right, "
        "and is the wording clear? Note the numbers you want changed. Letters are not shown, "
        "because options are shuffled for each student.",
        "",
        "`[x]` marks the keyed answer.",
    ]
    skill = None
    for number, question in enumerate(MORE_QUESTIONS, 1):
        if question["skill_slug"] != skill:
            skill = question["skill_slug"]
            parts += ["", f"## {skill}"]
        item = evidence[str(number)]
        label = LABELS[item["kind"]]
        where = f": <{item['where']}>" if item["where"] else ""
        parts += [
            "",
            f"### {number}. {question['prompt']}",
            "",
            f"*{question['difficulty']}, {question['topic_slug']}* · {label}{where}",
            "",
            _answer(question),
            "",
            f"**Explanation shown:** {question['explanation']}",
        ]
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
