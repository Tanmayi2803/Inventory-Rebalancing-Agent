"""Phase 4: the four API endpoints, through FastAPI's test client (no real server)."""

from __future__ import annotations

import httpx2
import pytest
from fastapi.testclient import TestClient

from app import config
from app.analysis import analyze_date
from app.main import app
from app.summaries import fallback_summary


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:   # "with" runs the startup data load
        yield c


# ---------------------------------------------------------------------------
# /api/health and /api/metadata
# ---------------------------------------------------------------------------


def test_health_reports_load_counts(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "datasets_loaded": 5,
        "exact_duplicate_rows_removed_total": 15,
        "conflicting_keys": 0,
        "reconstructed_closing_rows": 58,
    }


def test_metadata(client):
    response = client.get("/api/metadata")
    assert response.status_code == 200
    body = response.json()
    assert body["analysis_start"] == "2026-06-01"
    assert body["analysis_end"] == "2026-11-30"
    assert len(body["depots"]) == 8 and len(body["skus"]) == 20
    assert body["depots"][0] == {
        "depot_id": "D01", "city": "Mumbai", "region": "West",
        "storage_capacity_units": 24000, "replenishment_lead_time_days": 3,
    }
    # skus.csv row: S001,Wheat Flour 5kg,Staples,260,180,10
    assert body["skus"][0] == {
        "sku_id": "S001", "sku_name": "Wheat Flour 5kg", "category": "Staples",
        "shelf_life_days": 180,
    }
    assert [s["sku_id"] for s in body["skus"]] == [f"S{n:03d}" for n in range(1, 21)]
    assert body["thresholds"] == {
        "primary_window_days": 14, "primary_min_observations": 10,
        "fallback_window_days": 30, "fallback_min_observations": 20,
        "overstock_cover_days": 30, "overstock_low_max_days": 45,
        "overstock_medium_max_days": 60, "risk_buffer_days": 2,
        "shelf_life_exposure_pct": 100,
    }


# ---------------------------------------------------------------------------
# /api/analysis
# ---------------------------------------------------------------------------


def test_analysis_30_november(client):
    response = client.get("/api/analysis", params={"date": "2026-11-30"})
    assert response.status_code == 200
    body = response.json()
    assert body["date"] == "2026-11-30"
    assert len(body["rows"]) == 160
    assert body["status_counts"] == {
        "Stockout": 4, "Stockout Risk": 7, "Overstock": 4,
        "Healthy / Normal": 145, "Not Assessable": 0,
    }
    critical = sorted(
        (r["depot_id"], r["sku_id"]) for r in body["rows"]
        if r["main_status"] == config.STATUS_STOCKOUT
        and r["severity"] == config.SEVERITY_CRITICAL
    )
    assert critical == [("D01", "S004"), ("D01", "S009"), ("D02", "S020"), ("D03", "S017")]


def test_analysis_unknown_values_are_json_null(client):
    body = client.get("/api/analysis", params={"date": "2026-09-21"}).json()
    r = next(r for r in body["rows"] if (r["depot_id"], r["sku_id"]) == ("D07", "S014"))
    assert r["closing_stock"] is None
    assert r["days_of_cover"] is None
    assert r["severity"] is None
    assert r["consecutive_days_out"] is None
    assert r["closing_source"] == "missing_record"
    d07 = next(d for d in body["depots"] if d["depot_id"] == "D07")
    assert d07["known_closing_stock"] is None
    assert d07["capacity_utilisation_pct"] is None


@pytest.mark.parametrize("day", ["2026-06-01", "2026-09-15", "2026-09-21", "2026-11-30"])
def test_analysis_response_matches_engine_result(client, clean_data, day):
    body = client.get("/api/analysis", params={"date": day}).json()
    assert body == analyze_date(clean_data, day)


BAD_DATES = ["2026-13-01", "30-11-2026", "2026-11-3", "2026-05-31", "2026-12-01",
             "", "yesterday", "2026-02-30",
             "20261130", "2026-W48-1", "2026-11-30T00:00:00",
             " 2026-11-30"]  # leading space; the plain date is valid


@pytest.mark.parametrize("path", ["/api/analysis", "/api/summary", "/api/transfers"])
def test_missing_date_returns_400(client, path):
    assert client.get(path).status_code == 400


@pytest.mark.parametrize("path", ["/api/analysis", "/api/summary", "/api/transfers"])
@pytest.mark.parametrize("bad", BAD_DATES)
def test_bad_date_returns_400(client, path, bad):
    response = client.get(path, params={"date": bad})
    assert response.status_code == 400
    assert "detail" in response.json()


@pytest.mark.parametrize("path", ["/api/analysis", "/api/summary", "/api/transfers"])
def test_invalid_format_error_message(client, path):
    response = client.get(path, params={"date": "2026-11-3"})
    assert response.status_code == 400
    assert response.json() == {"detail": "date must be given as YYYY-MM-DD"}


@pytest.mark.parametrize("path", ["/api/analysis", "/api/summary", "/api/transfers"])
def test_out_of_range_error_message(client, path):
    response = client.get(path, params={"date": "2026-12-01"})
    assert response.status_code == 400
    assert response.json() == {"detail": "date must be between 2026-06-01 and 2026-11-30"}


@pytest.mark.parametrize("good", ["2026-06-01", "2026-11-30"])
def test_first_and_last_dates_are_accepted(client, good):
    assert client.get("/api/analysis", params={"date": good}).status_code == 200


# ---------------------------------------------------------------------------
# /api/summary
# ---------------------------------------------------------------------------


def test_summary_without_gemini(client, clean_data):
    response = client.get("/api/summary", params={"date": "2026-11-30"})
    assert response.status_code == 200
    body = response.json()
    assert list(body) == ["date", "ai_summary", "ai_status", "fallback_summary", "model"]
    assert body == {
        "date": "2026-11-30",
        "ai_summary": None,
        "ai_status": "unavailable",
        "fallback_summary": fallback_summary(analyze_date(clean_data, "2026-11-30")),
        "model": None,
    }


def test_summary_does_not_accept_a_posted_body(client):
    assert client.post("/api/summary?date=2026-11-30", json={"rows": []}).status_code == 405


# --- Phase 6: Gemini through a fake HTTP call (no test reaches Google) -----

FAKE_KEY = "fake-key-123-do-not-leak"
FAKE_REQUEST = httpx2.Request("POST", "https://example.invalid/models/x:generateContent")
GOOD_TEXT = "On 2026-11-30 there are 4 Stockout rows and 7 Stockout Risk rows."


def gemini_reply(text: str) -> dict:
    return {"candidates": [{"content": {"parts": [{"text": text}]}, "finishReason": "STOP"}]}


@pytest.fixture
def fake_gemini(monkeypatch):
    """Fake key and model, and a fake post_json that records each call."""
    from app import gemini_client

    monkeypatch.setenv("GEMINI_API_KEY", FAKE_KEY)
    monkeypatch.setenv("GEMINI_MODEL", "fake-model-1")
    state = {"calls": 0, "reply": gemini_reply(GOOD_TEXT), "error": None}

    def fake_post(url, body, api_key, timeout):
        state["calls"] += 1
        if state["error"] is not None:
            raise state["error"]
        return state["reply"]

    monkeypatch.setattr(gemini_client, "post_json", fake_post)
    return state


def test_summary_with_gemini_success(client, clean_data, fake_gemini):
    response = client.get("/api/summary", params={"date": "2026-11-30"})
    assert response.status_code == 200
    body = response.json()
    assert list(body) == ["date", "ai_summary", "ai_status", "fallback_summary", "model"]
    assert body == {
        "date": "2026-11-30",
        "ai_summary": GOOD_TEXT,
        "ai_status": "ok",
        # C10: the fallback is filled in on every response, also when AI works.
        "fallback_summary": fallback_summary(analyze_date(clean_data, "2026-11-30")),
        "model": "fake-model-1",
    }
    assert FAKE_KEY not in response.text
    assert FAKE_KEY not in str(response.headers)


@pytest.mark.parametrize(
    "error_or_text",
    [
        httpx2.ReadTimeout("timed out", request=FAKE_REQUEST),
        httpx2.ConnectError("CERTIFICATE_VERIFY_FAILED", request=FAKE_REQUEST),
        "PO000059 is in transit.",
        "Move 987654 units.",
    ],
)
def test_summary_failure_or_rejection_falls_back(client, clean_data, fake_gemini, error_or_text):
    if isinstance(error_or_text, str):
        fake_gemini["reply"] = gemini_reply(error_or_text)
    else:
        fake_gemini["error"] = error_or_text
    response = client.get("/api/summary", params={"date": "2026-11-30"})
    assert response.status_code == 200
    assert response.json() == {
        "date": "2026-11-30",
        "ai_summary": None,
        "ai_status": "unavailable",
        "fallback_summary": fallback_summary(analyze_date(clean_data, "2026-11-30")),
        "model": None,
    }
    assert FAKE_KEY not in response.text


def test_rejection_is_logged_with_the_culprit(client, fake_gemini, caplog):
    fake_gemini["reply"] = gemini_reply("Move 987654 units.")
    with caplog.at_level("WARNING", logger="app.summaries"):
        client.get("/api/summary", params={"date": "2026-11-30"})
    assert "AI summary unavailable for 2026-11-30" in caplog.text
    assert "987654" in caplog.text
    assert FAKE_KEY not in caplog.text


def test_summary_cache_reuses_success_only(client, fake_gemini, monkeypatch):
    params = {"date": "2026-11-30"}
    fake_gemini["error"] = httpx2.ReadTimeout("timed out", request=FAKE_REQUEST)
    client.get("/api/summary", params=params)
    client.get("/api/summary", params=params)
    assert fake_gemini["calls"] == 2          # failures are not cached

    fake_gemini["error"] = None
    assert client.get("/api/summary", params=params).json()["ai_status"] == "ok"
    assert client.get("/api/summary", params=params).json()["ai_status"] == "ok"
    assert fake_gemini["calls"] == 3          # second success came from the cache

    monkeypatch.setenv("GEMINI_MODEL", "fake-model-2")   # the model is part of the key
    assert client.get("/api/summary", params=params).json()["model"] == "fake-model-2"
    assert fake_gemini["calls"] == 4

    client.get("/api/summary", params={"date": "2026-11-29"})   # so is the date
    assert fake_gemini["calls"] == 5


def test_slow_summary_does_not_block_analysis(client, monkeypatch):
    """While a summary waits for Gemini, /api/analysis still answers."""
    import threading

    from app import gemini_client

    monkeypatch.setenv("GEMINI_API_KEY", FAKE_KEY)
    monkeypatch.setenv("GEMINI_MODEL", "fake-model-1")
    started, release = threading.Event(), threading.Event()

    def slow_post(url, body, api_key, timeout):
        started.set()
        release.wait(timeout=10)
        return gemini_reply(GOOD_TEXT)

    monkeypatch.setattr(gemini_client, "post_json", slow_post)
    results = {}
    worker = threading.Thread(
        target=lambda: results.setdefault(
            "summary", client.get("/api/summary", params={"date": "2026-11-30"})
        )
    )
    worker.start()
    try:
        assert started.wait(timeout=5), "the fake Gemini call never started"
        analysis = client.get("/api/analysis", params={"date": "2026-11-30"})
        assert analysis.status_code == 200
        assert worker.is_alive(), "the summary should still be waiting for Gemini"
    finally:
        release.set()
        worker.join(timeout=10)
    assert results["summary"].json()["ai_status"] == "ok"


# ---------------------------------------------------------------------------
# CORS (P4-9)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("origin", config.CORS_ORIGINS)
def test_cors_allows_local_react_origin(client, origin):
    response = client.get("/api/health", headers={"Origin": origin})
    assert response.headers.get("access-control-allow-origin") == origin


def test_cors_blocks_other_origins(client):
    response = client.get("/api/health", headers={"Origin": "http://example.com"})
    assert "access-control-allow-origin" not in response.headers


# ---------------------------------------------------------------------------
# Phase 7: /api/transfers (stretch goal, initial assumptions)
# ---------------------------------------------------------------------------


def test_transfers_endpoint_30_november(client, clean_data):
    from app.transfers import suggest_transfers

    response = client.get("/api/transfers", params={"date": "2026-11-30"})
    assert response.status_code == 200
    body = response.json()
    assert list(body) == ["date", "note", "receivers_total",
                          "receivers_with_same_sku_donor", "suggestions"]
    assert body == suggest_transfers(analyze_date(clean_data, "2026-11-30"), clean_data)
    assert [(s["from_depot_id"], s["to_depot_id"], s["quantity_units"])
            for s in body["suggestions"]] == [("D02", "D03", 120), ("D05", "D06", 216),
                                              ("D05", "D04", 288)]
    assert "initial assumptions" in body["note"]
    assert "do not change any status or number" in body["note"]


def test_transfers_endpoint_with_no_suggestions(client):
    body = client.get("/api/transfers", params={"date": "2026-09-21"}).json()
    assert body["suggestions"] == []
    assert body["receivers_with_same_sku_donor"] == 0


def test_transfers_call_does_not_change_analysis_or_summary(client):
    params = {"date": "2026-11-30"}
    analysis_before = client.get("/api/analysis", params=params).content
    summary_before = client.get("/api/summary", params=params).content
    client.get("/api/transfers", params=params)
    assert client.get("/api/analysis", params=params).content == analysis_before
    assert client.get("/api/summary", params=params).content == summary_before


def test_transfers_does_not_accept_a_posted_body(client):
    assert client.post("/api/transfers?date=2026-11-30", json={}).status_code == 405
