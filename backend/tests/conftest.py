"""Shared test fixtures."""

from __future__ import annotations

import hashlib
from pathlib import Path

import pandas as pd
import pytest

from app import config
from app.data_loader import load_and_clean

SOURCE_FILES = [
    config.INVENTORY_FILE,
    config.PURCHASE_ORDERS_FILE,
    config.DEPOTS_FILE,
    config.SKUS_FILE,
    config.TRANSFERS_FILE,
]


def file_checksums(data_dir: Path) -> dict[str, str]:
    """SHA-256 of each source CSV."""
    return {
        name: hashlib.sha256((data_dir / name).read_bytes()).hexdigest()
        for name in SOURCE_FILES
    }


@pytest.fixture(scope="session")
def clean_data():
    """The real dataset, loaded and cleaned once for the whole test run."""
    return load_and_clean(config.DATA_DIR)


def make_inventory(rows: list[dict]) -> pd.DataFrame:
    """Build a small inventory DataFrame with the same types the loader uses.

    Use None for a blank value.
    """
    df = pd.DataFrame(rows, columns=config.INVENTORY_COLUMNS)
    df["date"] = pd.to_datetime(df["date"], format="%Y-%m-%d")
    for col in config.INVENTORY_QUANTITY_COLUMNS:
        df[col] = pd.array(df[col].tolist(), dtype="Int64")
    return df


def clean_fixture(rows: list[dict]) -> pd.DataFrame:
    """Build a small inventory and run the Phase 1 cleaning steps on it."""
    from app import cleaning

    inv, _ = cleaning.remove_exact_duplicates(make_inventory(rows))
    inv, _ = cleaning.flag_conflicting_keys(inv)
    inv = cleaning.add_closing_stock_source(inv)
    return cleaning.check_movement_identity(inv)


def row(date, depot, sku, opening, received, demanded, sold, closing) -> dict:
    return {
        "date": date,
        "depot_id": depot,
        "sku_id": sku,
        "opening_stock": opening,
        "units_received": received,
        "units_demanded": demanded,
        "units_sold": sold,
        "closing_stock": closing,
    }


# A tiny but valid set of source files, used to test loader errors.
MINI_FILES = {
    config.DEPOTS_FILE: (
        "depot_id,city,region,storage_capacity_units,replenishment_lead_time_days\n"
        "D01,Mumbai,West,24000,3\n"
        "D02,Pune,West,16000,2\n"
    ),
    config.SKUS_FILE: (
        "sku_id,sku_name,category,unit_cost_inr,shelf_life_days,case_size\n"
        "S001,Wheat Flour 5kg,Staples,260,180,10\n"
    ),
    config.INVENTORY_FILE: (
        "date,depot_id,sku_id,opening_stock,units_received,units_demanded,units_sold,closing_stock\n"
        "2026-06-01,D01,S001,100,0,10,10,90\n"
        "2026-06-01,D02,S001,50,0,5,5,\n"
    ),
    config.PURCHASE_ORDERS_FILE: (
        "po_id,depot_id,sku_id,order_date,expected_arrival_date,actual_arrival_date,quantity\n"
        "PO1,D01,S001,2026-06-01,2026-06-04,,100\n"
    ),
    config.TRANSFERS_FILE: (
        "from_depot_id,to_depot_id,distance_km,transfer_cost_per_unit_inr,transfer_lead_time_days\n"
        "D01,D02,157,3.38,1\n"
        "D02,D01,157,3.38,1\n"
    ),
}


@pytest.fixture
def mini_data_dir(tmp_path: Path) -> Path:
    """Write the tiny source files into a temporary folder (not the real data/)."""
    for name, text in MINI_FILES.items():
        (tmp_path / name).write_text(text)
    return tmp_path


# ---------------------------------------------------------------------------
# Phase 6 safety: no test may reach Google, with or without backend/.env.
# ---------------------------------------------------------------------------


def _network_blocked(*args, **kwargs):
    raise RuntimeError("Real network calls are blocked in tests.")


@pytest.fixture(autouse=True)
def no_real_gemini(monkeypatch):
    """Runs for every test.

    * Clears GEMINI_API_KEY and GEMINI_MODEL, so results are the same whether
      or not backend/.env exists. Tests that need them set fake values.
    * Replaces the HTTP functions with one that fails loudly. Tests that need
      a reply install a fake post_json themselves.
    * Empties the in-memory AI summary cache.
    """
    from app import gemini_client, summaries

    monkeypatch.delenv(config.ENV_GEMINI_API_KEY, raising=False)
    monkeypatch.delenv(config.ENV_GEMINI_MODEL, raising=False)
    monkeypatch.setattr(gemini_client, "post_json", _network_blocked)
    monkeypatch.setattr(gemini_client.httpx2, "post", _network_blocked)
    monkeypatch.setattr(gemini_client.httpx2, "get", _network_blocked)
    summaries.clear_ai_cache()
    yield
    summaries.clear_ai_cache()
