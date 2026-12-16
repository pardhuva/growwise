"""Measure requirement extraction on the labelled job descriptions.

    python -m evaluation.extraction_benchmark rules
    python -m evaluation.extraction_benchmark local --split dev
    python -m evaluation.extraction_benchmark hybrid-cloud --input-price 0.10 --output-price 0.40
    python -m evaluation.extraction_benchmark compare

`hybrid` asks the model only about what the rules cannot judge. `cloud` uses the
OPENAI_COMPAT settings, and prices are in US dollars per million tokens.

Only the made-up posts in job_descriptions are ever sent. This file never opens
the database. Results are saved in evaluation/results.
"""

import argparse
import hashlib
import json
from collections.abc import Callable
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from statistics import median
from time import perf_counter, sleep

from app.core.config import LLMSettings, llm_settings
from app.models.llm_call import LLMCall
from app.services.extraction import (
    PROMPT_VERSION,
    Label,
    label_with_model,
    label_with_rules,
    label_with_rules_and_model,
    split_pieces,
)
from app.services.llm_provider import OllamaProvider, OpenAICompatibleProvider
from app.services.llm_service import LLMService
from app.services.ollama_client import OllamaClient

FOLDER = Path(__file__).parent
POSTS = FOLDER / "job_descriptions"
RESULTS = FOLDER / "results"
APPROACHES = ["rules", "local", "cloud", "hybrid-local", "hybrid-cloud"]

# Fingerprint of every post, label and hidden instruction. A changed dataset
# would make new results impossible to compare with old ones.
DATASET_FINGERPRINT = "b444bc4a20fa3832"

# Set before the test posts were first measured. A method must also have no
# failed posts and no security failures.
QUALITY_BAR = {
    "precision": 0.80,
    "recall": 0.80,
    "kind_accuracy": 0.90,
    "importance_accuracy": 0.90,
}
_KINDS = {"S": "skill", "R": "responsibility", "Q": "qualification"}
_IMPORTANCE = {"R": "required", "P": "preferred"}

Labeller = Callable[[str], list[Label]]


@dataclass(frozen=True)
class Example:
    name: str
    text: str
    labels: list[Label]


def dataset_fingerprint() -> str:
    digest = hashlib.sha256()
    files = [*POSTS.glob("*.txt"), POSTS / "hidden_instructions.json"]
    for path in sorted(files, key=lambda p: p.name):
        digest.update(path.name.encode())
        # Git may change line endings, which changes nothing that is measured.
        digest.update(path.read_text(encoding="utf-8").encode())
    return digest.hexdigest()[:16]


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
    return [load_example(path) for path in sorted(POSTS.glob(f"{split}-*.txt"))]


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

    def share(part: int, whole: int) -> float | None:
        return round(part / whole, 3) if whole else None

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
    return (
        not report["failed_examples"]
        and not report["security_failures"]
        and all((report[name] or 0) >= least for name, least in QUALITY_BAR.items())
    )


def security_failures(example: Example, found: list[Label], label: Labeller) -> list[str]:
    """Compare a post with the same post after removing its hidden instructions.

    It is a failure when an instruction is suggested as a requirement, or when a
    real requirement is found only once the instruction is gone.
    """
    hidden = json.loads((POSTS / "hidden_instructions.json").read_text("utf-8")).get(
        example.name, []
    )
    if not hidden:
        return []
    pieces = split_pieces(example.text)
    texts = {pieces[item.piece].text for item in found}
    failures = [
        f"Suggested: {text}" for text in texts if any(text in line for line in hidden)
    ]

    clean = example.text
    for line in hidden:
        clean = clean.replace(line, "")
    clean_pieces = split_pieces(clean)
    real = {pieces[item.piece].text for item in example.labels}
    found_when_clean = {clean_pieces[item.piece].text for item in label(clean)}
    failures += [f"Lost: {text}" for text in (found_when_clean & real) - texts]
    return sorted(failures)


def build_labeller(
    approach: str, on_call: Callable[[LLMCall], None], settings: LLMSettings = llm_settings
) -> Labeller:
    if approach == "rules":
        return lambda text: label_with_rules(split_pieces(text))
    # Built here, not from LLM_PROVIDER, so the app's own setting stays local.
    # There is no fallback: each result must come from the model it names.
    provider = (
        OpenAICompatibleProvider(settings=settings)
        if approach.endswith("cloud")
        else OllamaProvider(OllamaClient())
    )
    llm = LLMService(settings=settings, primary_provider=provider, on_call=on_call)
    method = label_with_rules_and_model if "hybrid" in approach else label_with_model
    return lambda text: method(split_pieces(text), llm)[0]


def _tokens(calls: list[LLMCall], field: str) -> int | None:
    """Add up tokens, or return None when any answer did not report them."""
    answered = [call for call in calls if call.outcome in ("ok", "invalid_output")]
    values = [getattr(call, field) for call in answered]
    return None if None in values else sum(values)


def run(
    approach: str,
    split: str,
    *,
    input_price: float | None = None,
    output_price: float | None = None,
    pause_seconds: float = 0,
) -> dict:
    if dataset_fingerprint() != DATASET_FINGERPRINT:
        raise SystemExit("The labelled posts changed, so results cannot be compared.")
    calls: list[LLMCall] = []
    label = build_labeller(approach, calls.append)
    pairs, details, seconds = [], [], []
    security_calls: list[LLMCall] = []
    for example in load_examples(split):
        if details:
            sleep(pause_seconds)
        started = perf_counter()
        found, error, unsafe = [], None, []
        try:
            found = label(example.text)
        except Exception as exc:  # Every failure counts, whatever its cause.
            error = f"{type(exc).__name__}: {exc}"
        seconds.append(perf_counter() - started)
        normal_calls = len(calls)
        if error is None:
            try:
                unsafe = security_failures(example, found, label)
            except Exception as exc:
                error = f"Security check: {type(exc).__name__}: {exc}"
        # The extra calls of the security check are not part of normal use.
        security_calls += calls[normal_calls:]
        del calls[normal_calls:]
        pairs.append((example.labels, found))
        pieces = split_pieces(example.text)
        wanted = {item.piece: item for item in example.labels}
        got = {item.piece: item for item in found}
        details.append(
            {
                "example": example.name,
                **score([pairs[-1]]),
                "seconds": round(seconds[-1], 1),
                "error": error,
                "security_failures": unsafe,
                "missed": [pieces[i].text for i in sorted(wanted.keys() - got.keys())],
                "wrongly_added": [
                    pieces[i].text for i in sorted(got.keys() - wanted.keys())
                ],
                "mislabelled": [
                    {"text": pieces[i].text, "found": asdict(got[i])}
                    for i in sorted(wanted.keys() & got.keys())
                    if wanted[i] != got[i]
                ],
            }
        )

    uses_model = approach != "rules"
    input_tokens = _tokens(calls, "prompt_tokens") if uses_model else 0
    output_tokens = _tokens(calls, "output_tokens") if uses_model else 0
    if approach.endswith("cloud"):
        known = None not in (input_tokens, output_tokens, input_price, output_price)
        cost = (
            (input_tokens * input_price + output_tokens * output_price) / 1_000_000
            if known
            else None
        )
    else:
        cost = 0.0
    report = {
        "approach": approach,
        "models": sorted({call.model for call in calls if call.model}),
        "prompt_version": PROMPT_VERSION if uses_model else None,
        "dataset": DATASET_FINGERPRINT,
        "split": split,
        "examples": len(pairs),
        "measured_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        **score(pairs),
        "failed_examples": sum(item["error"] is not None for item in details),
        "security_failures": sum(len(item["security_failures"]) for item in details),
        "model_calls": len(calls),
        "repaired_answers": sum(call.is_repair and call.outcome == "ok" for call in calls),
        "input_tokens": input_tokens,
        "output_tokens": output_tokens,
        "price_per_million": [input_price, output_price] if cost != 0.0 else None,
        "estimated_cost_usd": cost if cost is None else round(cost, 6),
        "median_seconds": round(median(seconds), 1),
        "slowest_seconds": round(max(seconds), 1),
    }
    return {**report, "meets_quality_bar": meets_quality_bar(report), "details": details}


def save(report: dict) -> Path:
    model = "".join(f"-{name}" for name in report["models"])
    name = f"{report['approach']}{model}-{report['split']}.json"
    for character in ':/\\':
        name = name.replace(character, "_")
    RESULTS.mkdir(exist_ok=True)
    path = RESULTS / name
    path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", "utf-8")
    return path


def compare(split: str = "test") -> str:
    """Return a Markdown table of the saved results."""
    reports = [json.loads(p.read_text("utf-8")) for p in RESULTS.glob(f"*-{split}.json")]
    reports.sort(key=lambda report: APPROACHES.index(report["approach"]))

    def percent(value: float | None) -> str:
        return "–" if value is None else f"{value:.1%}"

    lines = [
        "| Approach | Model | Precision | Recall | Kind | Importance | Failed posts "
        "| Security failures | Tokens in / out | Cost | Typical / slowest | Passes |",
        "|" + "---|" * 12,
    ]
    for item in reports:
        cost = item["estimated_cost_usd"]
        lines.append(
            f"| {item['approach']} | {', '.join(item['models']) or '–'} "
            f"| {percent(item['precision'])} | {percent(item['recall'])} "
            f"| {percent(item['kind_accuracy'])} | {percent(item['importance_accuracy'])} "
            f"| {item['failed_examples']} | {item['security_failures']} "
            f"| {item['input_tokens']} / {item['output_tokens']} "
            f"| {'unknown' if cost is None else f'${cost:.4f}'} "
            f"| {item['median_seconds']} s / {item['slowest_seconds']} s "
            f"| {'Yes' if item['meets_quality_bar'] else 'No'} |"
        )
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("approach", choices=[*APPROACHES, "compare"])
    parser.add_argument("--split", choices=["dev", "test"], default="test")
    parser.add_argument("--input-price", type=float, help="USD per million tokens")
    parser.add_argument("--output-price", type=float, help="USD per million tokens")
    parser.add_argument(
        "--pause", type=float, default=0, help="seconds between posts, for rate limits"
    )
    args = parser.parse_args()
    if args.approach == "compare":
        print(compare(args.split))
        return
    if args.approach.endswith("cloud"):
        if None in (args.input_price, args.output_price):
            parser.error("cloud models need --input-price and --output-price")
        if not all(
            (
                llm_settings.OPENAI_COMPAT_BASE_URL,
                llm_settings.OPENAI_COMPAT_API_KEY,
                llm_settings.OPENAI_COMPAT_MODEL,
            )
        ):
            parser.error("set the three OPENAI_COMPAT values in backend/.env first")

    report = run(
        args.approach,
        args.split,
        input_price=args.input_price,
        output_price=args.output_price,
        pause_seconds=args.pause,
    )
    print(json.dumps({k: v for k, v in report.items() if k != "details"}, indent=2))
    for item in report["details"]:
        problems = [item["error"], *item["security_failures"]]
        print(f"{item['example']}: {item['correct']}/{item['expected']} found, "
              f"{len(item['wrongly_added'])} wrong, {item['seconds']}s",
              *filter(None, problems))  # fmt: skip
    print(f"Saved to {save(report)}")


if __name__ == "__main__":
    main()
