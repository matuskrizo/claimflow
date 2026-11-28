"""The claim-processing pipeline.

    PDF -> text -> PII redaction -> extraction (LLM) -> grounding check (code)
        -> classification (LLM) + summary (LLM), in parallel -> routing (code)

Design principles:
* LLM where language understanding is needed; deterministic code for checks and decisions.
* Every LLM call is recorded (model, prompt version, tokens, latency, cost, error).
* No step failure crashes the request: the claim is routed to manual review with the reason.
"""

from __future__ import annotations

import json
import logging
import uuid
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime

from pydantic import BaseModel

from . import prompts
from .config import Settings
from .llm.base import LLMClient, LLMError, T
from .pdf_text import PdfTextError, extract_text
from .pii import redact
from .policies import load_register
from .routing import decide_route
from .rules import load_rules
from .schemas import (
    ClaimClassification,
    ClaimExtraction,
    ClaimResult,
    ClaimSummary,
    LLMCallRecord,
    Route,
    RoutingDecision,
)
from .verification import verify

log = logging.getLogger("claimflow.pipeline")

OutboundHook = Callable[[str, str], None]  # (step, text sent to the LLM)

STEP_LABELS = {"extract": "Extrakcia údajov", "classify": "Klasifikácia", "summarize": "Zhrnutie"}


def _user_message(document: str, extraction: BaseModel | None = None) -> str:
    parts = [f"<document>\n{document}\n</document>"]
    if extraction is not None:
        data = extraction.model_dump(mode="json", exclude={"evidence"})
        parts.append(f"<extracted_data>\n{json.dumps(data, ensure_ascii=False)}\n</extracted_data>")
    return "\n\n".join(parts)


class ClaimPipeline:
    def __init__(
        self,
        llm: LLMClient,
        settings: Settings,
        on_llm_request: OutboundHook | None = None,
    ) -> None:
        self.llm = llm
        self.settings = settings
        self.on_llm_request = on_llm_request
        self.rules = load_rules(settings.rules_path)
        self.policies = load_register(settings.policies_dir / "register.json")

    # -- one LLM step ------------------------------------------------------------------------

    def _call(
        self,
        step: str,
        schema: type[T],
        model: str,
        user: str,
        claim_id: str,
        calls: list[LLMCallRecord],
        errors: list[str],
    ) -> T | None:
        prompt = prompts.load(step)
        if self.on_llm_request:
            self.on_llm_request(step, user)
        try:
            resp = self.llm.structured(system=prompt.text, user=user, schema=schema, model=model)
        except LLMError as exc:
            calls.append(
                LLMCallRecord(
                    step=step,
                    provider=self.llm.provider,
                    model=model,
                    prompt_version=prompt.id,
                    ok=False,
                    error=str(exc),
                )  # fmt: skip
            )
            errors.append(f"{STEP_LABELS.get(step, step)}: {exc}")
            log.warning("llm_call_failed", extra={"claim_id": claim_id, "step": step})
            return None

        record = LLMCallRecord(
            step=step,
            provider=self.llm.provider,
            model=resp.model,
            prompt_version=prompt.id,
            input_tokens=resp.input_tokens,
            output_tokens=resp.output_tokens,
            latency_ms=round(resp.latency_ms, 1),
            cost_usd=resp.cost_usd,
        )
        calls.append(record)
        log.info("llm_call", extra={"claim_id": claim_id, **record.model_dump()})
        return resp.output

    # -- whole claim -------------------------------------------------------------------------

    def process(
        self,
        pdf_bytes: bytes,
        filename: str,
        *,
        claim_id: str | None = None,
        created: datetime | None = None,
    ) -> ClaimResult:
        claim_id = claim_id or uuid.uuid4().hex[:12]
        created = created or datetime.now(UTC)
        try:
            text = extract_text(pdf_bytes)
        except PdfTextError as exc:
            return ClaimResult(
                id=claim_id, filename=filename, created_at=created, status="failed",
                routing=RoutingDecision(
                    route=Route.MANUAL_REVIEW, reasons=[str(exc)], needs_human_review=True
                ),
                errors=[str(exc)],
            )  # fmt: skip
        return self.process_text(text, filename, claim_id=claim_id, created=created)

    def process_text(
        self,
        text: str,
        filename: str,
        *,
        claim_id: str | None = None,
        created: datetime | None = None,
    ) -> ClaimResult:
        claim_id = claim_id or uuid.uuid4().hex[:12]
        created = created or datetime.now(UTC)
        calls: list[LLMCallRecord] = []
        errors: list[str] = []
        s = self.settings

        redacted = redact(text)
        doc = redacted.text

        extraction = self._call(
            "extract", ClaimExtraction, s.extraction_model, _user_message(doc),
            claim_id, calls, errors,
        )  # fmt: skip
        checks = verify(extraction, doc) if extraction else []

        # Classification and summary do not depend on each other -> run them concurrently.
        with ThreadPoolExecutor(max_workers=2) as pool:
            f_cls = pool.submit(
                self._call, "classify", ClaimClassification, s.classification_model,
                _user_message(doc, extraction), claim_id, calls, errors,
            )  # fmt: skip
            f_sum = pool.submit(
                self._call, "summarize", ClaimSummary, s.summary_model,
                _user_message(doc), claim_id, calls, errors,
            )  # fmt: skip
            classification, summary = f_cls.result(), f_sum.result()

        routing = decide_route(
            extraction,
            classification,
            checks,
            rules=self.rules,
            policies=self.policies,
        )

        return ClaimResult(
            id=claim_id,
            filename=filename,
            created_at=created,
            status="processed" if extraction and classification else "failed",
            extraction=extraction,
            field_checks=checks,
            classification=classification,
            summary=summary,
            routing=routing,
            pii_redactions=redacted.counts,
            llm_calls=calls,
            total_cost_usd=round(sum(c.cost_usd for c in calls), 6),
            # extract runs first, then classify + summarize in parallel
            total_latency_ms=round(_wall_time(calls), 1),
            errors=errors,
        )


def _wall_time(calls: list[LLMCallRecord]) -> float:
    by_step = {c.step: c.latency_ms for c in calls}
    return by_step.get("extract", 0.0) + max(
        by_step.get("classify", 0.0), by_step.get("summarize", 0.0)
    )
