import json

import pytest
from fastapi.testclient import TestClient

from claimflow.api import create_app
from claimflow.config import Settings


@pytest.fixture
def client(settings, pipeline, store):
    with TestClient(create_app(settings, pipeline, store)) as c:
        yield c


def upload(client, data: bytes, name="claim.pdf", **kw):
    return client.post("/api/claims", files={"file": (name, data, "application/pdf")}, **kw)


def test_health(client):
    body = client.get("/api/health").json()
    assert body["status"] == "ok"
    assert body["llm_provider"] == "heuristic"
    assert set(body["prompts"]) == {"extract", "classify", "summarize"}


def test_upload_list_get_review_and_metrics(client, form_pdf):
    created = upload(client, form_pdf).json()
    assert created["routing"]["route"] == "fast_track"

    listed = client.get("/api/claims").json()
    assert [c["id"] for c in listed] == [created["id"]]

    fetched = client.get(f"/api/claims/{created['id']}").json()
    assert fetched["extraction"]["policy_number"] == "4053464097"

    reviewed = client.post(
        f"/api/claims/{created['id']}/review",
        json={"reviewer": "adjuster.1", "approved_route": "motor_claims",
              "corrections": {"estimated_amount": 900.0}, "comment": "Updated quote"},
    ).json()  # fmt: skip
    assert reviewed["status"] == "reviewed"

    metrics = client.get("/api/metrics").json()
    assert metrics["claims_total"] == 1
    assert metrics["steps"]["extract"]["calls"] == 1


def test_rejects_non_pdf(client):
    assert upload(client, b"hello", "note.txt").status_code == 415


def test_rejects_too_large(client, settings):
    big = b"%PDF" + b"0" * (settings.max_upload_mb * 1024 * 1024 + 1)
    assert upload(client, big).status_code == 413


def test_unknown_claim_404(client):
    assert client.get("/api/claims/nope").status_code == 404


def test_api_key_required_when_configured(tmp_path, pipeline, store, form_pdf):
    s = Settings(llm_provider="heuristic", api_key="secret", database_path=tmp_path / "x.db")
    with TestClient(create_app(s, pipeline, store)) as c:
        assert upload(c, form_pdf).status_code == 401
        assert upload(c, form_pdf, headers={"X-API-Key": "secret"}).status_code == 200


@pytest.mark.parametrize("limit", [-1, 0, 501])
def test_list_rejects_limit_out_of_range(client, limit):
    # SQLite treats LIMIT -1 as "no limit", so an unchecked value would dump every claim.
    assert client.get(f"/api/claims?limit={limit}").status_code == 422


def test_review_rejects_oversized_fields(client, form_pdf):
    claim_id = upload(client, form_pdf).json()["id"]
    url = f"/api/claims/{claim_id}/review"

    too_long_name = {"reviewer": "x" * 101, "approved_route": "motor_claims"}
    too_many_fixes = {
        "reviewer": "adjuster.1",
        "approved_route": "motor_claims",
        "corrections": {f"field_{i}": "x" for i in range(21)},
    }
    too_long_comment = {"reviewer": "a", "approved_route": "motor_claims", "comment": "x" * 2001}

    for body in (too_long_name, too_many_fixes, too_long_comment):
        assert client.post(url, json=body).status_code == 422


def test_evals_endpoint_returns_latest_report_per_provider(settings, pipeline, store, tmp_path):
    reports = tmp_path / "evals" / "reports"
    reports.mkdir(parents=True)
    report = {"provider": "anthropic", "cases": 30, "metrics": {"routing_accuracy": 0.8}}
    (reports / "anthropic-latest.json").write_text(json.dumps(report))
    app_settings = settings.model_copy(update={"evals_dir": tmp_path / "evals"})

    with TestClient(create_app(app_settings, pipeline, store)) as c:
        body = c.get("/api/evals").json()

    assert body["runs"]["anthropic"]["metrics"]["routing_accuracy"] == 0.8
    assert "heuristic" not in body["runs"]


def test_evals_endpoint_without_reports_is_empty(settings, pipeline, store, tmp_path):
    app_settings = settings.model_copy(update={"evals_dir": tmp_path / "missing"})

    with TestClient(create_app(app_settings, pipeline, store)) as c:
        assert c.get("/api/evals").json() == {"runs": {}}


def test_upload_errors_are_slovak(client):
    # The UI shows `detail` to the claims handler.
    assert upload(client, b"not a pdf").json()["detail"] == "Podporované sú iba súbory PDF."
    assert client.get("/api/claims/nope").json()["detail"] == "Udalosť sa nenašla."


def test_rules_endpoint_lists_rules_in_order(client):
    rules = client.get("/api/rules").json()

    assert [r["name"] for r in rules["rules"]][:3] == [
        "Neúplné alebo nepodložené údaje",
        "Problém so zmluvou",
        "Krátko po uzatvorení zmluvy",
    ]
    assert rules["rules"][-1]["route"] == "by_line"


def test_original_pdf_is_stored_and_served_inline(client, form_pdf):
    claim_id = upload(client, form_pdf).json()["id"]

    res = client.get(f"/api/claims/{claim_id}/document")

    assert res.status_code == 200
    assert res.headers["content-type"] == "application/pdf"
    assert res.headers["content-disposition"].startswith("inline")
    assert res.content == form_pdf


@pytest.mark.parametrize("claim_id", ["000000000000", "..%2F..%2Fetc", "abc"])
def test_document_of_unknown_or_malformed_claim_is_404(client, claim_id):
    assert client.get(f"/api/claims/{claim_id}/document").status_code == 404


def test_policy_pdf_is_served_from_register(settings, pipeline, store, tmp_path):
    policies = tmp_path / "policies"
    policies.mkdir()
    (policies / "4053464097.pdf").write_bytes(b"%PDF-1.4 policy")
    app_settings = settings.model_copy(update={"policies_dir": policies})

    with TestClient(create_app(app_settings, pipeline, store)) as c:
        ok = c.get("/api/policies/4053464097")
        missing = c.get("/api/policies/4099999999")
        bad = c.get("/api/policies/..%2Fsecret")

    assert ok.status_code == 200 and ok.content == b"%PDF-1.4 policy"
    assert ok.headers["content-disposition"].startswith("inline")
    assert missing.status_code == 404
    assert missing.json()["detail"] == "Poistná zmluva sa v registri nenašla."
    assert bad.status_code == 404
