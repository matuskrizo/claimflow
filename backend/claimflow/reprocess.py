"""Re-run stored claims through the current pipeline (prompts, rules) from their original PDF.

Stored results never change on their own: after a prompt or rule change, claims processed before
it still show the old output (e.g. English rationale from classify.v1). This command re-processes
every claim that has its original PDF, keeping its id, creation time and the handler's review.

Run:  claimflow-reprocess          (uses CLAIMFLOW_* settings / .env; calls the LLM per claim)
"""

from __future__ import annotations

from .config import get_settings
from .llm import build_llm
from .pipeline import ClaimPipeline
from .storage import ClaimStore


def reprocess_all(pipeline: ClaimPipeline, store: ClaimStore) -> list[str]:
    done = []
    for item in store.list(limit=500):
        path = store.document_path(item["id"])
        old = store.get(item["id"])
        if path is None or old is None:
            continue
        new = pipeline.process(
            path.read_bytes(), old.filename, claim_id=old.id, created=old.created_at
        )
        if old.review is not None:
            new.review = old.review
            new.status = "reviewed"
        store.save(new)
        done.append(old.id)
    return done


def main() -> None:
    settings = get_settings()
    pipeline = ClaimPipeline(build_llm(settings), settings)
    store = ClaimStore(settings.database_path)
    done = reprocess_all(pipeline, store)
    print(f"Re-processed {len(done)} claim(s) with the current prompts and rules.")


if __name__ == "__main__":
    main()
