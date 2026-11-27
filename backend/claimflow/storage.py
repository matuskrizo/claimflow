"""SQLite persistence for claims and LLM call telemetry.

SQLite keeps the demo dependency-free. The repository interface is small on purpose; replacing it
with PostgreSQL (e.g. Azure Database for PostgreSQL) only touches this module.
"""

from __future__ import annotations

import json
import sqlite3
import statistics
import threading
from pathlib import Path

from .schemas import ClaimResult, ClaimReview

SCHEMA = """
CREATE TABLE IF NOT EXISTS claims (
    id TEXT PRIMARY KEY,
    filename TEXT NOT NULL,
    created_at TEXT NOT NULL,
    status TEXT NOT NULL,
    route TEXT,
    needs_review INTEGER,
    payload TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS llm_calls (
    claim_id TEXT NOT NULL REFERENCES claims(id),
    step TEXT NOT NULL,
    provider TEXT NOT NULL,
    model TEXT NOT NULL,
    prompt_version TEXT NOT NULL,
    input_tokens INTEGER,
    output_tokens INTEGER,
    latency_ms REAL,
    cost_usd REAL,
    ok INTEGER,
    error TEXT
);
CREATE INDEX IF NOT EXISTS idx_claims_created ON claims(created_at DESC);
"""


class ClaimStore:
    def __init__(self, path: Path | str) -> None:
        if str(path) != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(str(path), check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._lock = threading.Lock()
        with self._lock:
            self._conn.executescript(SCHEMA)

    def save(self, claim: ClaimResult) -> None:
        route = claim.routing.route.value if claim.routing else None
        review = int(claim.routing.needs_human_review) if claim.routing else 1
        with self._lock, self._conn:
            self._conn.execute(
                "INSERT OR REPLACE INTO claims VALUES (?,?,?,?,?,?,?)",
                (claim.id, claim.filename, claim.created_at.isoformat(), claim.status, route,
                 review, claim.model_dump_json()),
            )  # fmt: skip
            self._conn.execute("DELETE FROM llm_calls WHERE claim_id = ?", (claim.id,))
            self._conn.executemany(
                "INSERT INTO llm_calls VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                [
                    (claim.id, c.step, c.provider, c.model, c.prompt_version, c.input_tokens,
                     c.output_tokens, c.latency_ms, c.cost_usd, int(c.ok), c.error)
                    for c in claim.llm_calls
                ],
            )  # fmt: skip

    def get(self, claim_id: str) -> ClaimResult | None:
        with self._lock:
            row = self._conn.execute(
                "SELECT payload FROM claims WHERE id = ?", (claim_id,)
            ).fetchone()
        return ClaimResult.model_validate_json(row["payload"]) if row else None

    def list(self, limit: int = 100) -> list[dict]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT id, filename, created_at, status, route, needs_review, payload "
                "FROM claims ORDER BY created_at DESC LIMIT ?",
                (limit,),
            ).fetchall()
        out = []
        for r in rows:
            payload = json.loads(r["payload"])
            cls = payload.get("classification") or {}
            ext = payload.get("extraction") or {}
            out.append(
                {
                    "id": r["id"],
                    "filename": r["filename"],
                    "created_at": r["created_at"],
                    "status": r["status"],
                    "route": r["route"],
                    "needs_review": bool(r["needs_review"]),
                    "line_of_business": cls.get("line_of_business"),
                    "urgency": cls.get("urgency"),
                    "claimant_name": ext.get("claimant_name"),
                    "estimated_amount": ext.get("estimated_amount"),
                    "reviewed": payload.get("review") is not None,
                }
            )
        return out

    def add_review(self, claim_id: str, review: ClaimReview) -> ClaimResult | None:
        claim = self.get(claim_id)
        if claim is None:
            return None
        claim.review = review
        claim.status = "reviewed"
        self.save(claim)
        return claim

    def metrics(self) -> dict:
        with self._lock:
            claims = self._conn.execute("SELECT route, needs_review, status FROM claims").fetchall()
            calls = self._conn.execute(
                "SELECT claim_id, step, model, latency_ms, cost_usd, ok, input_tokens, "
                "output_tokens FROM llm_calls"
            ).fetchall()

        total = len(claims)
        by_route: dict[str, int] = {}
        for c in claims:
            by_route[c["route"] or "none"] = by_route.get(c["route"] or "none", 0) + 1

        steps: dict[str, dict] = {}
        for step in sorted({c["step"] for c in calls}):
            rows = [c for c in calls if c["step"] == step]
            lat = sorted(c["latency_ms"] for c in rows if c["ok"])
            steps[step] = {
                "calls": len(rows),
                "error_rate": round(1 - sum(c["ok"] for c in rows) / len(rows), 4),
                "latency_p50_ms": round(statistics.median(lat), 1) if lat else None,
                "latency_p95_ms": round(_percentile(lat, 95), 1) if lat else None,
                "avg_cost_usd": round(sum(c["cost_usd"] for c in rows) / len(rows), 6),
                "avg_input_tokens": round(sum(c["input_tokens"] for c in rows) / len(rows)),
                "avg_output_tokens": round(sum(c["output_tokens"] for c in rows) / len(rows)),
            }

        total_cost = sum(c["cost_usd"] for c in calls)
        return {
            "claims_total": total,
            "claims_by_route": by_route,
            "human_review_rate": round(sum(c["needs_review"] for c in claims) / total, 4)
            if total
            else None,
            "failed_claims": sum(1 for c in claims if c["status"] == "failed"),
            "total_cost_usd": round(total_cost, 4),
            "avg_cost_per_claim_usd": round(total_cost / total, 6) if total else None,
            "steps": steps,
        }


def _percentile(values: list[float], pct: float) -> float:
    if not values:
        return 0.0
    k = (len(values) - 1) * pct / 100
    lo, hi = int(k), min(int(k) + 1, len(values) - 1)
    return values[lo] + (values[hi] - values[lo]) * (k - lo)
