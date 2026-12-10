"""Phase 1: loading and validating the five source CSVs."""

from __future__ import annotations

from datetime import date

import pandas as pd
import pytest

from app import config
from app.data_loader import DataValidationError, load_and_clean


# ---------------------------------------------------------------------------
# Real dataset
# ---------------------------------------------------------------------------


def test_all_five_datasets_load(clean_data):
    assert clean_data.raw_inventory_row_count == 29_255
    assert len(clean_data.purchase_orders) == 2_318
    assert len(clean_data.depots) == 8
    assert len(clean_data.skus) == 20
    assert len(clean_data.transfers) == 56


def test_required_columns_present(clean_data):
    assert set(config.INVENTORY_COLUMNS) <= set(clean_data.inventory.columns)
    assert set(config.PURCHASE_ORDER_COLUMNS) <= set(clean_data.purchase_orders.columns)
    assert set(config.DEPOT_COLUMNS) <= set(clean_data.depots.columns)
    assert set(config.SKU_COLUMNS) <= set(clean_data.skus.columns)
    assert set(config.TRANSFER_COLUMNS) <= set(clean_data.transfers.columns)


def test_dates_are_parsed_as_dates(clean_data):
    assert pd.api.types.is_datetime64_any_dtype(clean_data.inventory["date"])
    po = clean_data.purchase_orders
    for col in ["order_date", "expected_arrival_date", "actual_arrival_date"]:
        assert pd.api.types.is_datetime64_any_dtype(po[col])


def test_blank_actual_arrival_stays_blank(clean_data):
    # 61 orders have no actual arrival date. They stay missing, not filled.
    assert clean_data.purchase_orders["actual_arrival_date"].isna().sum() == 61


def test_analysis_range_depots_and_skus(clean_data):
    assert clean_data.analysis_start == date(2026, 6, 1)
    assert clean_data.analysis_end == date(2026, 11, 30)
    assert clean_data.depot_ids == [f"D0{i}" for i in range(1, 9)]
    assert clean_data.sku_ids == [f"S{i:03d}" for i in range(1, 21)]


def test_transfer_table_covers_every_depot_pair(clean_data):
    assert clean_data.transfer_pair_issues == {
        "missing_pairs": [],
        "duplicate_pairs": [],
        "self_pairs": [],
    }


# ---------------------------------------------------------------------------
# Startup must stop with a clear error on bad input
# ---------------------------------------------------------------------------


def test_mini_files_load(mini_data_dir):
    data = load_and_clean(mini_data_dir)
    assert len(data.inventory) == 2


def _replace_in_file(path, old, new):
    path.write_text(path.read_text().replace(old, new))


def test_missing_column_stops_startup(mini_data_dir):
    _replace_in_file(mini_data_dir / config.INVENTORY_FILE, "units_sold", "sold")
    with pytest.raises(DataValidationError, match="missing required column"):
        load_and_clean(mini_data_dir)


def test_unparseable_date_stops_startup(mini_data_dir):
    _replace_in_file(mini_data_dir / config.INVENTORY_FILE, "2026-06-01,D02", "01/06/2026,D02")
    with pytest.raises(DataValidationError, match="unparseable date"):
        load_and_clean(mini_data_dir)


def test_unparseable_po_date_stops_startup(mini_data_dir):
    _replace_in_file(mini_data_dir / config.PURCHASE_ORDERS_FILE, "2026-06-04", "June 4")
    with pytest.raises(DataValidationError, match="unparseable date"):
        load_and_clean(mini_data_dir)


def test_unknown_depot_stops_startup(mini_data_dir):
    _replace_in_file(mini_data_dir / config.INVENTORY_FILE, "D02,S001", "D99,S001")
    with pytest.raises(DataValidationError, match="unknown depot_id"):
        load_and_clean(mini_data_dir)


def test_unknown_sku_stops_startup(mini_data_dir):
    _replace_in_file(mini_data_dir / config.PURCHASE_ORDERS_FILE, "D01,S001", "D01,S999")
    with pytest.raises(DataValidationError, match="unknown sku_id"):
        load_and_clean(mini_data_dir)


def test_unknown_transfer_depot_stops_startup(mini_data_dir):
    _replace_in_file(mini_data_dir / config.TRANSFERS_FILE, "D02,D01", "D02,D77")
    with pytest.raises(DataValidationError, match="unknown to_depot_id"):
        load_and_clean(mini_data_dir)


def test_non_numeric_quantity_stops_startup(mini_data_dir):
    _replace_in_file(mini_data_dir / config.INVENTORY_FILE, ",10,10,90", ",ten,10,90")
    with pytest.raises(DataValidationError, match="non-numeric"):
        load_and_clean(mini_data_dir)


def test_blank_inventory_quantity_is_missing_not_zero(mini_data_dir):
    data = load_and_clean(mini_data_dir)
    d02 = data.inventory[data.inventory["depot_id"] == "D02"].iloc[0]
    assert pd.isna(d02["closing_stock"])
