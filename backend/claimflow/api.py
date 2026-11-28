"""HTTP API (FastAPI).

POST /api/claims               upload a PDF, run the pipeline, return the structured result
GET  /api/claims               list processed claims
GET  /api/claims/{id}          full result incl. evidence and LLM call telemetry
POST /api/claims/{id}/review   human decision + corrections (feeds the golden dataset)
GET  /api/metrics              cost, latency, error and human-review rates
GET  /api/evals                latest offline evaluation report per provider
GET  /api/rules                routing rules (routing_rules.toml) in evaluation order
GET  /api/claims/{id}/document original PDF, shown inline
GET  /api/policies/{number}    policy document from the register, shown inline
GET  /api/health               liveness / configuration check
"""

from __future__ import annotations

import json
import re
import secrets
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, File, Header, HTTPException, Query, Request, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse

from . import __version__, prompts
from .config import Settings, get_settings
from .llm import build_llm
from .logging_setup import configure_logging
from .pipeline import ClaimPipeline
from .rules import load_rules
from .schemas import ClaimResult, ClaimReview
from .storage import ClaimStore

_POLICY_NUMBER = re.compile(r"^\d{6,12}$")


def _inline_pdf(path, filename: str) -> FileResponse:
    # Generic file name: never echo user input into a response header.
    return FileResponse(
        path,
        media_type="application/pdf",
        headers={"Content-Disposition": f'inline; filename="{filename}"'},
    )


def create_app(
    settings: Settings | None = None,
    pipeline: ClaimPipeline | None = None,
    store: ClaimStore | None = None,
) -> FastAPI:
    settings = settings or get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        configure_logging()
        app.state.settings = settings
        app.state.pipeline = pipeline or ClaimPipeline(build_llm(settings), settings)
        app.state.store = store or ClaimStore(settings.database_path)
        yield

    app = FastAPI(title="ClaimFlow", version=__version__, lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_methods=["GET", "POST"],
        allow_headers=["*"],
    )

    def require_api_key(x_api_key: str | None = Header(default=None)) -> None:
        expected = settings.api_key
        if expected is None:
            return
        if x_api_key is None or not secrets.compare_digest(x_api_key, expected.get_secret_value()):
            raise HTTPException(status_code=401, detail="Neplatný alebo chýbajúci X-API-Key.")

    def store_of(request: Request) -> ClaimStore:
        return request.app.state.store

    @app.get("/api/health")
    def health(request: Request) -> dict:
        return {
            "status": "ok",
            "version": __version__,
            "llm_provider": request.app.state.pipeline.llm.provider,
            "prompts": {name: prompts.load(name).id for name in prompts.ACTIVE_VERSIONS},
        }

    @app.post("/api/claims", response_model=ClaimResult, dependencies=[Depends(require_api_key)])
    async def create_claim(request: Request, file: UploadFile = File(...)) -> ClaimResult:
        max_bytes = settings.max_upload_mb * 1024 * 1024
        data = await file.read(max_bytes + 1)
        if len(data) > max_bytes:
            raise HTTPException(413, f"Súbor je väčší ako {settings.max_upload_mb} MB.")
        if not data.startswith(b"%PDF"):
            raise HTTPException(415, "Podporované sú iba súbory PDF.")
        # The pipeline is blocking (HTTP calls to the LLM) -> keep the event loop free.
        result = await run_in_threadpool(
            request.app.state.pipeline.process, data, file.filename or "upload.pdf"
        )
        store_of(request).save(result)
        store_of(request).save_document(result.id, data)
        return result

    @app.get("/api/claims", dependencies=[Depends(require_api_key)])
    def list_claims(request: Request, limit: int = Query(100, ge=1, le=500)) -> list[dict]:
        return store_of(request).list(limit=limit)

    @app.get(
        "/api/claims/{claim_id}",
        response_model=ClaimResult,
        dependencies=[Depends(require_api_key)],
    )
    def get_claim(claim_id: str, request: Request) -> ClaimResult:
        claim = store_of(request).get(claim_id)
        if claim is None:
            raise HTTPException(404, "Udalosť sa nenašla.")
        return claim

    @app.post(
        "/api/claims/{claim_id}/review",
        response_model=ClaimResult,
        dependencies=[Depends(require_api_key)],
    )
    def review_claim(claim_id: str, review: ClaimReview, request: Request) -> ClaimResult:
        claim = store_of(request).add_review(claim_id, review)
        if claim is None:
            raise HTTPException(404, "Udalosť sa nenašla.")
        return claim

    @app.get("/api/metrics", dependencies=[Depends(require_api_key)])
    def metrics(request: Request) -> dict:
        return store_of(request).metrics()

    @app.get(
        "/api/claims/{claim_id}/document",
        response_class=FileResponse,
        dependencies=[Depends(require_api_key)],
    )
    def claim_document(claim_id: str, request: Request) -> FileResponse:
        path = store_of(request).document_path(claim_id)
        if path is None:
            raise HTTPException(404, "Originálny dokument nie je uložený.")
        return _inline_pdf(path, f"udalost-{claim_id}.pdf")

    @app.get(
        "/api/policies/{number}",
        response_class=FileResponse,
        dependencies=[Depends(require_api_key)],
    )
    def policy_document(number: str) -> FileResponse:
        path = settings.policies_dir / f"{number}.pdf"
        if not _POLICY_NUMBER.match(number) or not path.is_file():
            raise HTTPException(404, "Poistná zmluva sa v registri nenašla.")
        return _inline_pdf(path, f"zmluva-{number}.pdf")

    @app.get("/api/rules", dependencies=[Depends(require_api_key)])
    def rules() -> dict:
        return load_rules(settings.rules_path).model_dump(mode="json")

    @app.get("/api/evals", dependencies=[Depends(require_api_key)])
    def evals() -> dict:
        """Latest eval report per provider (written by `python -m evals.run_evals`)."""
        runs = {}
        for provider in ("heuristic", "anthropic"):
            path = settings.evals_dir / "reports" / f"{provider}-latest.json"
            if path.is_file():
                runs[provider] = json.loads(path.read_text(encoding="utf-8"))
        return {"runs": runs}

    return app


def run() -> None:
    import uvicorn

    uvicorn.run("claimflow.api:create_app", factory=True, host="0.0.0.0", port=8000)
