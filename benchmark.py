"""Avalie um lote local sem iniciar a API: python benchmark.py examples.json."""

import argparse
from pathlib import Path

from evaluator import evaluate_batch
from schemas import Batch


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("--output", type=Path, default=Path("report.json"))
    args = parser.parse_args()
    batch = Batch.model_validate_json(args.input.read_text(encoding="utf-8"))
    result = evaluate_batch(batch)
    args.output.write_text(result.model_dump_json(indent=2) + "\n", encoding="utf-8")
    print(result.summary.model_dump_json(indent=2))


if __name__ == "__main__":
    main()
