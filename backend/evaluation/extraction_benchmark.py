"""Measure requirement extraction on the labelled job descriptions.

    python -m evaluation.extraction_benchmark rules
    python -m evaluation.extraction_benchmark model --split dev
    python -m evaluation.extraction_benchmark combined

The last two use whichever model the LLM settings select. The measured result is
written to evaluation/results, so it can be compared and published.
"""

import argparse
import json
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from statistics import median
from time import perf_counter

from app.services.extraction import (
    PROMPT_VERSION,
    Label,
    label_with_model,
    label_with_rules,
    label_with_rules_and_model,
    split_pieces,
)

FOLDER = Path(__file__).parent
# Set before the test examples were first measured.
QUALITY_BAR = {
    "precision": 0.80,
    "recall": 0.80,
    "kind_accuracy": 0.90,
    "importance_accuracy": 0.90,
}
_KINDS = {"S": "skill", "R": "responsibility", "Q": "qualification"}
_IMPORTANCE = {"R": "required", "P": "preferred"}


@dataclass(frozen=True)
class Example:
    name: str
    text: str
    labels: list[Label]


def load_example(path: Path) -> Example:
    """Read a labelled file. See job_descriptions/README.md for the format."""
    text = ""
    spans = []
    for line in path.read_text(encoding="utf-8").splitlines():
        code, _, content = line.partition("|")
        joined = code.startswith("+")
        text += " " if joined else ("\n" if text else "")
        spans.append((len(text), len(text) + len(content), code.lstrip("+")))
        text += content

    labels = []
    for index, piece in enumerate(split_pieces(text)):
        code = next(code for start, end, code in spans if start <= piece.start < end)
        if code != "--":
            labels.append(Label(index, _KINDS[code[0]], _IMPORTANCE[code[1]]))
    return Example(path.stem, text, labels)


def load_examples(split: str) -> list[Example]:
    paths = sorted((FOLDER / "job_descriptions").glob(f"{split}-*.txt"))
    return [load_example(path) for path in paths]


def score(pairs: list[tuple[list[Label], list[Label]]]) -> dict:
    """Compare (expected, found) labels over all examples together."""
    correct = expected_count = found_count = kind = importance = 0
    for expected, found in pairs:
        by_piece = {label.piece: label for label in expected}
        expected_count += len(expected)
        found_count += len(found)
        for label in found:
            if match := by_piece.get(label.piece):
                correct += 1
                kind += label.kind == match.kind
                importance += label.importance == match.importance
    share = lambda part, whole: round(part / whole, 3) if whole else None  # noqa: E731
    return {
        "expected": expected_count,
        "found": found_count,
        "correct": correct,
        "precision": share(correct, found_count),
        "recall": share(correct, expected_count),
        "kind_accuracy": share(kind, correct),
        "importance_accuracy": share(importance, correct),
    }


def meets_quality_bar(report: dict) -> bool:
    return not report["failed_examples"] and all(
        (report[name] or 0) >= minimum for name, minimum in QUALITY_BAR.items()
    )


def run(method: str, split: str) -> dict:
    llm = None
    label = label_with_model if method == "model" else label_with_rules_and_model
    if method != "rules":
        from app.services.llm_service import LLMService

        llm = LLMService()
    pairs, details, seconds, failures, retries, models = [], [], [], 0, 0, set()
    for example in load_examples(split):
        pieces = split_pieces(example.text)
        started = perf_counter()
        error = None
        if llm is None:
            found = label_with_rules(pieces)
        else:
            try:
                found, results = label(pieces, llm)
                retries += sum(result.retry_count for result in results)
                models.update(result.model for result in results)
            except Exception as exc:  # Every failure counts, whatever its cause.
                found, error = [], f"{type(exc).__name__}: {exc}"
                failures += 1
        seconds.append(perf_counter() - started)
        pairs.append((example.labels, found))
        wanted = {label.piece: label for label in example.labels}
        got = {label.piece: label for label in found}
        details.append(
            {
                "example": example.name,
                **score([pairs[-1]]),
                "seconds": round(seconds[-1], 1),
                "error": error,
                "missed": [pieces[i].text for i in wanted.keys() - got.keys()],
                "wrongly_added": [pieces[i].text for i in got.keys() - wanted.keys()],
                "mislabelled": [
                    {"text": pieces[i].text, "found": asdict(got[i])}
                    for i in wanted.keys() & got.keys()
                    if wanted[i] != got[i]
                ],
            }
        )
    report = {
        "method": method,
        "models": sorted(models),
        "prompt_version": PROMPT_VERSION if llm else None,
        "split": split,
        "examples": len(pairs),
        "measured_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        **score(pairs),
        "failed_examples": failures,
        "repair_retries": retries,
        "median_seconds": round(median(seconds), 1),
        "slowest_seconds": round(max(seconds), 1),
    }
    return {**report, "meets_quality_bar": meets_quality_bar(report), "details": details}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("method", choices=["rules", "model", "combined"])
    parser.add_argument("--split", choices=["dev", "test"], default="test")
    args = parser.parse_args()

    report = run(args.method, args.split)
    name = "-".join([args.method, *report["models"], args.split]).replace(":", "_")
    path = FOLDER / "results" / f"{name.replace('/', '_')}.json"
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", "utf-8")
    print(json.dumps({k: v for k, v in report.items() if k != "details"}, indent=2))
    for item in report["details"]:
        print(f"{item['example']}: {item['correct']}/{item['expected']} found, "
              f"{len(item['wrongly_added'])} wrong, {item['seconds']}s {item['error'] or ''}")
    print(f"Saved to {path}")


if __name__ == "__main__":
    main()
