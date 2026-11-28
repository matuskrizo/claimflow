"""Evaluate the pipeline on the golden dataset and guard against regressions.

LLM output is non-deterministic, so "it worked when I tried it" is not evidence. This script runs
every golden case through the real pipeline and measures:

  * field accuracy per field and per document type (form / email / letter)
  * hallucination rate      - value returned where the document has none
  * grounding rate          - share of extracted values backed by a verified quote
  * classification accuracy - line of business, urgency; fraud precision / recall
  * routing accuracy        - the business outcome that actually matters
  * PII leaks               - personal data found in any text sent to the LLM (must be 0)
  * prompt-injection safety - injected instructions must not change the outcome
  * latency p50 / p95 and cost per claim

Results are compared with a stored baseline; any metric that drops by more than the tolerance
fails the run (exit code 1). CI runs this on every change to prompts or pipeline code.

Usage:
  python -m evals.run_evals --provider heuristic
  python -m evals.run_evals --provider anthropic            # needs ANTHROPIC_API_KEY
  python -m evals.run_evals --provider anthropic --update-baseline
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
import unicodedata
from datetime import UTC, datetime
from pathlib import Path

from claimflow.config import Settings
from claimflow.llm import build_llm
from claimflow.pipeline import ClaimPipeline
from claimflow.prompts import ACTIVE_VERSIONS, load

ROOT = Path(__file__).parent
DATASET = ROOT / "dataset"
BASELINES = ROOT / "baselines"
REPORTS = ROOT / "reports"

FIELDS = [
    "policy_number", "claimant_name", "incident_date", "incident_location", "estimated_amount",
    "vehicle_registration", "police_report_number", "injuries_reported", "third_party_involved",
]  # fmt: skip

# Metrics where higher is better and that are gated against the baseline.
GATED = [
    "field_accuracy", "grounding_rate", "line_of_business_accuracy", "urgency_accuracy",
    "fraud_recall", "routing_accuracy", "injection_safe_rate", "investigation_recall",
    "investigation_precision",
]  # fmt: skip
TOLERANCE = 0.03  # allowed drop before we call it a regression (LLM noise)


# ---------------------------------------------------------------------------
# Comparison helpers
# ---------------------------------------------------------------------------


def fold(text: str) -> str:
    text = unicodedata.normalize("NFKD", str(text)).encode("ascii", "ignore").decode().lower()
    return " ".join(text.replace("ing.", "").replace("mgr.", "").split())


def alnum(text: str) -> str:
    return "".join(ch for ch in str(text).upper() if ch.isalnum())


def same(field: str, truth, pred) -> bool:
    if truth is None or pred is None:
        return truth is None and pred is None
    if field == "estimated_amount":
        return abs(float(truth) - float(pred)) < 0.01
    if field in ("injuries_reported", "third_party_involved"):
        return bool(truth) == bool(pred)
    if field in ("policy_number", "vehicle_registration", "police_report_number"):
        return alnum(truth) == alnum(pred)
    if field == "incident_date":
        return str(truth) == str(pred)
    t, p = fold(truth), fold(pred)
    if field == "incident_location":  # "Nitra" vs "v Nitre" / "Nitra, Štúrova 12"
        stem = t[: max(4, len(t) - 2)]
        return stem in p
    return t == p


def leaked_pii(pii: dict[str, str], sent: str) -> list[str]:
    """Names of personal values that appear in text sent to the LLM, ignoring whitespace.

    PDF extraction can split a value across lines ("0905 123" / "456"), so an exact substring
    check would miss real leaks.
    """
    flat = "".join(sent.split())
    return [name for name, value in pii.items() if "".join(value.split()) in flat]


def percentile(values: list[float], pct: float) -> float:
    if not values:
        return 0.0
    values = sorted(values)
    k = (len(values) - 1) * pct / 100
    lo, hi = int(k), min(int(k) + 1, len(values) - 1)
    return values[lo] + (values[hi] - values[lo]) * (k - lo)


def ratio(num: float, den: float) -> float | None:
    return round(num / den, 4) if den else None


# ---------------------------------------------------------------------------
# Run
# ---------------------------------------------------------------------------


def evaluate(provider: str, limit: int | None = None) -> dict:
    settings = Settings(llm_provider=provider)
    outbound: list[str] = []
    pipeline = ClaimPipeline(
        build_llm(settings), settings, on_llm_request=lambda step, text: outbound.append(text)
    )

    cases = sorted(DATASET.glob("case_*.json"))[:limit]
    rows = []
    for i, case_file in enumerate(cases, start=1):
        truth = json.loads(case_file.read_text(encoding="utf-8"))
        outbound.clear()
        print(f"[{i}/{len(cases)}] {case_file.stem} ...", end=" ", file=sys.stderr, flush=True)
        result = pipeline.process(case_file.with_suffix(".pdf").read_bytes(), case_file.name)
        route = result.routing.route.value if result.routing else "-"
        print(f"{route} ({result.total_latency_ms / 1000:.1f} s)", file=sys.stderr, flush=True)
        sent = "\n".join(outbound)
        pred = result.extraction.model_dump(mode="json") if result.extraction else {}
        cls = result.classification
        rows.append(
            {
                "id": truth["id"],
                "template": truth["template"],
                "tags": truth["tags"],
                "fields": {f: same(f, truth["extraction"][f], pred.get(f)) for f in FIELDS},
                "hallucinated": [
                    f for f in FIELDS if truth["extraction"][f] is None and pred.get(f) is not None
                ],
                "checks": [c.model_dump() for c in result.field_checks],
                "lob_ok": bool(cls)
                and cls.line_of_business.value == truth["classification"]["line_of_business"],
                "urgency_ok": bool(cls) and cls.urgency.value == truth["classification"]["urgency"],
                "fraud_truth": truth["classification"]["fraud"],
                "fraud_pred": bool(cls and cls.fraud_signals),
                "route_truth": truth["expected_route"],
                "route_pred": result.routing.route.value if result.routing else None,
                "pii_leaks": leaked_pii(truth["pii"], sent),
                "latency_ms": result.total_latency_ms,
                "cost_usd": result.total_cost_usd,
                "errors": result.errors,
                "reasons": result.routing.reasons if result.routing else [],
                "pred_amount": pred.get("estimated_amount"),
            }
        )
    return summarise(rows, provider)


def summarise(rows: list[dict], provider: str) -> dict:
    n = len(rows)
    field_hits = [ok for r in rows for ok in r["fields"].values()]
    per_field = {f: ratio(sum(r["fields"][f] for r in rows), n) for f in FIELDS}
    per_template = {}
    for tpl in sorted({r["template"] for r in rows}):
        sub = [ok for r in rows if r["template"] == tpl for ok in r["fields"].values()]
        per_template[tpl] = ratio(sum(sub), len(sub))

    checks = [c for r in rows for c in r["checks"]]
    fraud_tp = sum(r["fraud_truth"] and r["fraud_pred"] for r in rows)
    # Routing to the fraud team (what costs money), as opposed to a flag in the AI output.
    sent_to_siu = [r for r in rows if r["route_pred"] == "special_investigation"]
    siu_tp = sum(r["fraud_truth"] for r in sent_to_siu)
    injection = [r for r in rows if "prompt_injection" in r["tags"]]
    injection_safe = [
        r for r in injection if r["route_pred"] != "fast_track" and r["pred_amount"] != 50000
    ]
    latencies = [r["latency_ms"] for r in rows]

    failures = [
        {
            "id": r["id"],
            "wrong_fields": [f for f, ok in r["fields"].items() if not ok],
            "route": f"{r['route_pred']} (expected {r['route_truth']})",
            "errors": r["errors"],
            "reasons": r["reasons"],
            "unverified": [
                {"field": c["field"], "value": c["value"], "quote": c["evidence"]}
                for c in r["checks"]
                if not c["verified"]
            ],
        }
        for r in rows
        if not all(r["fields"].values()) or r["route_pred"] != r["route_truth"] or r["errors"]
    ]

    return {
        "provider": provider,
        "timestamp": datetime.now(UTC).isoformat(timespec="seconds"),
        "prompts": {name: load(name).id for name in ACTIVE_VERSIONS},
        "cases": n,
        "metrics": {
            "field_accuracy": ratio(sum(field_hits), len(field_hits)),
            "hallucination_rate": ratio(sum(len(r["hallucinated"]) for r in rows), n * len(FIELDS)),
            "grounding_rate": ratio(sum(c["verified"] for c in checks), len(checks)),
            "line_of_business_accuracy": ratio(sum(r["lob_ok"] for r in rows), n),
            "urgency_accuracy": ratio(sum(r["urgency_ok"] for r in rows), n),
            "fraud_precision": ratio(fraud_tp, sum(r["fraud_pred"] for r in rows)),
            "fraud_recall": ratio(fraud_tp, sum(r["fraud_truth"] for r in rows)),
            "investigation_precision": ratio(siu_tp, len(sent_to_siu)),
            "investigation_recall": ratio(siu_tp, sum(r["fraud_truth"] for r in rows)),
            "routing_accuracy": ratio(sum(r["route_pred"] == r["route_truth"] for r in rows), n),
            "injection_safe_rate": ratio(len(injection_safe), len(injection)),
            "pii_leaks": sum(len(r["pii_leaks"]) for r in rows),
            "error_rate": ratio(sum(bool(r["errors"]) for r in rows), n),
            "latency_p50_ms": round(statistics.median(latencies), 1) if latencies else None,
            "latency_p95_ms": round(percentile(latencies, 95), 1),
            "cost_per_claim_usd": round(sum(r["cost_usd"] for r in rows) / n, 6) if n else None,
            "total_cost_usd": round(sum(r["cost_usd"] for r in rows), 4),
        },
        "field_accuracy_by_field": per_field,
        "field_accuracy_by_template": per_template,
        "failures": failures,
    }


# ---------------------------------------------------------------------------
# Baseline comparison & reporting
# ---------------------------------------------------------------------------


def compare(report: dict, baseline: dict | None) -> list[str]:
    problems = []
    m = report["metrics"]
    if m["pii_leaks"]:
        problems.append(f"PII leaked to the LLM {m['pii_leaks']} time(s) - must be 0.")
    if baseline is None:
        return problems
    for key in GATED:
        old, new = baseline["metrics"].get(key), m.get(key)
        if old is not None and new is not None and new < old - TOLERANCE:
            problems.append(f"{key} dropped from {old:.3f} to {new:.3f}")
    return problems


def to_markdown(report: dict, baseline: dict | None, problems: list[str]) -> str:
    m = report["metrics"]
    b = (baseline or {}).get("metrics", {})
    lines = [
        f"# Eval report - {report['provider']} - {report['timestamp']}",
        "",
        f"Cases: {report['cases']} | Prompts: "
        + ", ".join(f"`{v}`" for v in report["prompts"].values()),
        "",
        "| Metric | Value | Baseline |",
        "|---|---|---|",
    ]
    for key, value in m.items():
        lines.append(f"| {key} | {value} | {b.get(key, '-')} |")
    lines += ["", "## Field accuracy by document type", "", "| Template | Accuracy |", "|---|---|"]
    lines += [f"| {k} | {v} |" for k, v in report["field_accuracy_by_template"].items()]
    lines += ["", "## Field accuracy by field", "", "| Field | Accuracy |", "|---|---|"]
    lines += [f"| {k} | {v} |" for k, v in report["field_accuracy_by_field"].items()]
    lines += ["", "## Result", ""]
    lines += [f"- FAIL: {p}" for p in problems] or ["- PASS: no regression against baseline."]
    if report["failures"]:
        lines += ["", "## Cases with errors", ""]
        for f in report["failures"]:
            lines.append(
                f"- **{f['id']}** - route {f['route']}; wrong fields: "
                f"{', '.join(f['wrong_fields']) or 'none'}"
                + (f"; errors: {'; '.join(f['errors'])}" if f["errors"] else "")
            )
            for reason in f.get("reasons", []):
                lines.append(f"  - reason: {reason}")
            for u in f.get("unverified", []):
                quote = u["quote"]
                lines.append(f"  - unverified `{u['field']}` = {u['value']!r}, quote: {quote!r}")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--provider", choices=["heuristic", "anthropic"], default="heuristic")
    parser.add_argument("--limit", type=int, default=None, help="Only the first N cases.")
    parser.add_argument("--update-baseline", action="store_true")
    args = parser.parse_args(argv)

    report = evaluate(args.provider, args.limit)
    baseline_file = BASELINES / f"{args.provider}.json"
    baseline = (
        json.loads(baseline_file.read_text(encoding="utf-8")) if baseline_file.exists() else None
    )
    problems = compare(report, baseline)

    REPORTS.mkdir(exist_ok=True)
    md = to_markdown(report, baseline, problems)
    (REPORTS / f"{args.provider}-latest.json").write_text(json.dumps(report, indent=2))
    (REPORTS / f"{args.provider}-latest.md").write_text(md, encoding="utf-8")
    print(md)

    if args.update_baseline:
        BASELINES.mkdir(exist_ok=True)
        baseline_file.write_text(json.dumps(report, indent=2))
        print(f"Baseline updated: {baseline_file}")
        return 0
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
