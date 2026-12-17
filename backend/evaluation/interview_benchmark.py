"""Measure how often the Interview Agent judges a key point correctly.

Run from `backend` with Ollama running:

    python -m evaluation.interview_benchmark

The answers are made up, and no prompt or limit was chosen by looking at them.
They are private, so that they can be used again. To run this, write your own in
`interview_answers.json`. `tests/test_agents.py` shows the format.
"""

import json
import os
from pathlib import Path
from time import monotonic

# No database is used, but the settings ask for an address.
os.environ["DATABASE_URL"] = "sqlite://"

from app.services.agents import interview  # noqa: E402
from app.services.agents.model import AgentModel  # noqa: E402
from app.services.llm_provider import OllamaProvider  # noqa: E402
from app.services.llm_service import LLMService  # noqa: E402
from app.services.ollama_client import get_ollama_client  # noqa: E402

ANSWERS = Path(__file__).with_name("interview_answers.json")


def load_examples() -> list[tuple[str, str, bool]]:
    """Return each key point with an answer, and whether the answer says it."""
    return [
        (point, answer["text"], bool(covered))
        for question in json.loads(ANSWERS.read_text(encoding="utf-8"))
        for answer in question["answers"]
        for point, covered in zip(question["points"], answer["covered"], strict=True)
    ]


def score(expected: list[bool], judged: list[bool]) -> dict[str, int]:
    pairs = list(zip(expected, judged, strict=True))
    return {
        "points": len(pairs),
        "judged_correctly": sum(e == j for e, j in pairs),
        "said_and_found": sum(e and j for e, j in pairs),
        "said_but_missed": sum(e and not j for e, j in pairs),
        "not_said_but_credited": sum(j and not e for e, j in pairs),
    }


def main() -> None:
    examples = load_examples()
    model = AgentModel(
        LLMService(primary_provider=OllamaProvider(client=get_ollama_client())),
        max_calls=len(examples),
        seconds=3600,
    )
    started = monotonic()
    judged = []
    for point, answer, covered in examples:
        result = interview.is_covered(point, answer, model)
        judged.append(result)
        if result != covered:
            kind = "missed" if covered else "wrongly credited"
            print(f"{kind}: {point} <- {answer}")
    print(json.dumps(score([e[2] for e in examples], judged), indent=2))
    print(f"prompt {interview.CHECK_VERSION}, model {model.model_name}, "
          f"{monotonic() - started:.0f} s")


if __name__ == "__main__":
    main()
