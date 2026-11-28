"""Run the pipeline on the demo PDFs and compare the result with the expected values.

This is an exploratory check, not a regression gate: several demo cases are designed to fail
with the current pipeline (see "known_gap" in each JSON and demo-pdf/README.md).

Run from the repository root:
    backend/.venv/bin/python demo-pdf/run_demo.py                      # heuristic, offline
    backend/.venv/bin/python demo-pdf/run_demo.py --provider anthropic # Claude, needs .env
    backend/.venv/bin/python demo-pdf/run_demo.py --only demo_04 -v    # one case, details
    backend/.venv/bin/python demo-pdf/run_demo.py --dir backend/evals/dataset --only case_11 -v \
        --provider anthropic                                           # a golden-dataset case
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE.parent / "backend"))  # reuse the comparison rules of the evals

from claimflow.config import Settings  # noqa: E402
from claimflow.llm import build_llm  # noqa: E402
from claimflow.pipeline import ClaimPipeline  # noqa: E402
from evals.run_evals import FIELDS, same  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--provider", default="heuristic", choices=["heuristic", "anthropic"])
    parser.add_argument("--dir", type=Path, default=HERE, help="folder with PDF + JSON cases")
    parser.add_argument("--only", help="run a single case, e.g. demo_04")
    parser.add_argument("-v", "--verbose", action="store_true", help="print field details")
    args = parser.parse_args()

    settings = Settings(llm_provider=args.provider)
    pipeline = ClaimPipeline(build_llm(settings), settings)

    files = sorted(p for p in args.dir.glob("*.json") if p.with_suffix(".pdf").exists())
    if args.only:
        files = [f for f in files if f.stem == args.only]

    route_ok = 0
    total_cost = 0.0
    print(f"{'case':<9} {'expected':<22} {'actual':<22} {'fields':<7} gap")
    for case_file in files:
        gt = json.loads(case_file.read_text(encoding="utf-8"))
        result = pipeline.process(case_file.with_suffix(".pdf").read_bytes(), case_file.name)
        pred = result.extraction.model_dump(mode="json") if result.extraction else {}
        hits = {f: same(f, gt["extraction"][f], pred.get(f)) for f in FIELDS}
        actual = result.routing.route.value if result.routing else "-"
        ok = actual == gt["expected_route"]
        route_ok += ok
        total_cost += result.total_cost_usd
        mark = "OK " if ok else "XX "
        gap = "known gap" if gt.get("known_gap") else ""
        print(f"{gt['id']:<9} {gt['expected_route']:<22} {mark + actual:<22} "
              f"{sum(hits.values())}/{len(hits):<5} {gap}")  # fmt: skip
        if args.verbose:
            for f, hit in hits.items():
                if not hit:
                    print(f"    {f}: expected {gt['extraction'][f]!r}, got {pred.get(f)!r}")
            for c in result.field_checks:
                if not c.verified:
                    print(f"    unverified: {c.field} = {c.value!r} (quote: {c.evidence!r})")
            if result.routing:
                print(f"    reasons: {' '.join(result.routing.reasons)}")
            if result.summary:
                print(f"    summary: {result.summary.summary_sk}")

    print(f"\nRouting correct: {route_ok}/{len(files)} | cost: ${total_cost:.4f}")


if __name__ == "__main__":
    main()
