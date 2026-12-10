"""FastAPI app: loads the data once, checks the date, and serves five GET endpoints.

Run from the backend folder:  .venv/bin/uvicorn app.main:app --reload

Python does every calculation (analysis.py). This file only validates input
and returns the result. A bad or missing date returns 400 (blueprint G).
"""

from __future__ import annotations

import re
from contextlib import asynccontextmanager
from datetime import date

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware

from app import config
from app.analysis import analyze_date
from app.data_loader import CleanData, load_and_clean
from app.schemas import (
    AnalysisResponse,
    HealthResponse,
    MetadataResponse,
    SummaryResponse,
    TransferResponse,
)
from app.summaries import summary_response
from app.transfers import suggest_transfers

DATE_PATTERN = re.compile(r"\d{4}-\d{2}-\d{2}")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Load and clean the five CSVs once at startup. Bad data stops startup."""
    app.state.data = load_and_clean()
    yield


app = FastAPI(title="Inventory Rebalancing Agent API", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=config.CORS_ORIGINS,
    allow_methods=["GET"],
    allow_headers=["*"],
)


def _data(request: Request) -> CleanData:
    return request.app.state.data


def parse_analysis_date(value: str | None, data: CleanData) -> date:
    """Accept only YYYY-MM-DD within the data's range; otherwise 400."""
    if value is None or not DATE_PATTERN.fullmatch(value):
        raise HTTPException(status_code=400, detail="date must be given as YYYY-MM-DD")
    try:
        day = date.fromisoformat(value)
    except ValueError:
        raise HTTPException(status_code=400, detail=f"{value} is not a valid date")
    if not data.analysis_start <= day <= data.analysis_end:
        raise HTTPException(
            status_code=400,
            detail=f"date must be between {data.analysis_start} and {data.analysis_end}",
        )
    return day


@app.get("/api/health", response_model=HealthResponse)
def health(request: Request):
    data = _data(request)
    quality = data.quality_summary()
    loaded = [data.inventory, data.purchase_orders, data.depots, data.skus, data.transfers]
    return {
        "status": "ok",
        "datasets_loaded": len(loaded),
        "exact_duplicate_rows_removed_total": quality["exact_duplicate_rows_removed_total"],
        "conflicting_keys": quality["conflicting_keys"],
        "reconstructed_closing_rows": quality["reconstructed_closing_rows"],
    }


@app.get("/api/metadata", response_model=MetadataResponse)
def metadata(request: Request):
    data = _data(request)
    return {
        "analysis_start": data.analysis_start,
        "analysis_end": data.analysis_end,
        "depots": data.depots.to_dict("records"),
        "skus": data.skus[["sku_id", "sku_name", "category", "shelf_life_days"]]
        .to_dict("records"),
        "thresholds": {
            "primary_window_days": config.PRIMARY_WINDOW_DAYS,
            "primary_min_observations": config.PRIMARY_MIN_OBSERVATIONS,
            "fallback_window_days": config.FALLBACK_WINDOW_DAYS,
            "fallback_min_observations": config.FALLBACK_MIN_OBSERVATIONS,
            "overstock_cover_days": config.OVERSTOCK_COVER_DAYS,
            "overstock_low_max_days": config.OVERSTOCK_LOW_MAX_DAYS,
            "overstock_medium_max_days": config.OVERSTOCK_MEDIUM_MAX_DAYS,
            "risk_buffer_days": config.RISK_BUFFER_DAYS,
            "shelf_life_exposure_pct": config.SHELF_LIFE_EXPOSURE_PCT,
        },
    }


@app.get("/api/analysis", response_model=AnalysisResponse)
def analysis(request: Request, date: str | None = None):
    data = _data(request)
    return analyze_date(data, parse_analysis_date(date, data))


@app.get("/api/summary", response_model=SummaryResponse)
def summary(request: Request, date: str | None = None):
    """Gemini's checked explanation, or ai_status "unavailable", plus the fallback.

    This is a plain "def" endpoint on purpose: FastAPI runs it in a worker
    thread, so waiting up to GEMINI_TIMEOUT_SECONDS for Gemini does not block
    /api/analysis or any other request.
    """
    data = _data(request)
    return summary_response(analyze_date(data, parse_analysis_date(date, data)))


@app.get("/api/transfers", response_model=TransferResponse)
def transfers(request: Request, date: str | None = None):
    """Phase 7 (stretch goal): transfer suggestions for planner review.

    Based on initial assumptions (config.py, T1-T8). Separate from
    /api/analysis, which it does not change. Gemini is not involved.
    """
    data = _data(request)
    return suggest_transfers(analyze_date(data, parse_analysis_date(date, data)), data)
