from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from pipeline.config import RESULTS_DIR
from pipeline.orchestrator import run_phase2_for_record
from pipeline.storage import write_json


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run all Phase 2 criterion agents for one record.")
    parser.add_argument("record_id", help="Record id, e.g. case6_nakamura_cti")
    parser.add_argument(
        "--output-path",
        type=Path,
        default=None,
        help="Optional explicit output path. Defaults to results/<record_id>.phase2.json",
    )
    parser.add_argument(
        "--mock",
        action="store_true",
        help="Skip live model adjudication and return fallback inconclusive outputs.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    result = run_phase2_for_record(args.record_id, use_mock=args.mock)
    output_path = args.output_path or RESULTS_DIR / f"{args.record_id}.phase2.json"
    write_json(output_path, result.to_dict())
    print(json.dumps({"result_path": str(output_path), "summary": result.summary}, indent=2))


if __name__ == "__main__":
    main()
