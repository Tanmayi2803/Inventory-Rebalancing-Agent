"""Phase 4: the full per-date result (analysis.analyze_date).

Covers the result shape, null handling, reason text, per-row warnings,
depot capacity, the data-quality block, order lists and leakage.
"""

from __future__ import annotations

import json
from dataclasses import replace

import pandas as pd
import pytest

from app import analysis
from app import classification as cl
from app import config
from app.data_loader import load_and_clean
from tests.conftest import file_checksums

ROW_FIELDS = [
    "depot_id", "city", "region", "sku_id", "sku_name", "category",
    "shelf_life_days", "main_status", "severity", "closing_stock",
    "closing_source", "units_demanded", "units_sold", "unmet_demand",
    "unmet_demand_rate_pct", "average_daily_demand", "demand_window_days",
    "demand_observation_count", "days_of_cover", "target_stock", "excess_stock",
    "cover_to_shelf_life_pct", "potential_shelf_life_exposure",
    "consecutive_days_out", "risk_horizon_days", "projected_stockout_date",
    "projection", "planned_receipts", "overdue_orders", "reason",
    "data_quality_warnings",
]
DEPOT_FIELDS = [
    "depot_id", "city", "region", "storage_capacity_units", "known_closing_stock",
    "reconstructed_sku_count", "missing_sku_count", "capacity_status",
    "capacity_utilisation_pct",
]


@pytest.fixture(scope="session")
def all_results(clean_data):
    """analyze_date for every date in the real file, computed once."""
    days = pd.date_range(clean_data.analysis_start, clean_data.analysis_end)
    return {d.date().isoformat(): analysis.analyze_date(clean_data, d) for d in days}


def _row(result, depot_id, sku_id):
    return next(r for r in result["rows"]
                if (r["depot_id"], r["sku_id"]) == (depot_id, sku_id))


def _depot(result, depot_id):
    return next(d for d in result["depots"] if d["depot_id"] == depot_id)


# ---------------------------------------------------------------------------
# Every real date
# ---------------------------------------------------------------------------


def test_every_date_has_160_rows_and_counts_sum_to_160(all_results):
    assert len(all_results) == 183
    for result in all_results.values():
        assert len(result["rows"]) == 160
        assert sum(result["status_counts"].values()) == 160
        assert list(result["status_counts"]) == config.ALL_STATUSES


def test_every_row_and_depot_has_exactly_the_blueprint_fields(all_results):
    for result in all_results.values():
        assert list(result) == ["date", "status_counts", "data_quality", "depots", "rows"]
        assert len(result["depots"]) == 8
        for depot in result["depots"]:
            assert list(depot) == DEPOT_FIELDS
        for r in result["rows"]:
            assert list(r) == ROW_FIELDS


def test_every_result_is_valid_json_without_nan(all_results):
    for result in all_results.values():
        json.dumps(result, allow_nan=False)  # raises on NaN or non-JSON values


def test_consecutive_days_out_is_always_null(all_results):
    for result in all_results.values():
        assert all(r["consecutive_days_out"] is None for r in result["rows"])


def test_status_and_severity_reuse_phase3(clean_data, all_results):
    for day in ["2026-06-01", "2026-09-15", "2026-09-21", "2026-11-30"]:
        classified = cl.classify_date(
            clean_data.inventory, clean_data.purchase_orders, clean_data.depots,
            clean_data.skus, day, clean_data.depot_ids, clean_data.sku_ids,
        )
        result = all_results[day]
        assert result["status_counts"] == cl.status_counts(classified)
        for r in result["rows"]:
            expected = classified.loc[(r["depot_id"], r["sku_id"])]
            assert r["main_status"] == expected["main_status"]
            sev = expected["severity"]
            assert r["severity"] == (None if pd.isna(sev) else sev)


def test_numbers_are_unrounded(all_results):
    r = _row(all_results["2026-11-30"], "D05", "S013")
    assert r["days_of_cover"] == pytest.approx(70.37, abs=0.01)
    assert r["days_of_cover"] != round(r["days_of_cover"], 2)


def test_reason_never_says_in_transit_or_stuck(all_results):
    for result in all_results.values():
        for r in result["rows"]:
            text = r["reason"].lower()
            assert r["reason"]
            assert "in transit" not in text and "stuck" not in text


def test_only_stockout_risk_rows_have_a_projected_stockout_date(all_results):
    for result in all_results.values():
        for r in result["rows"]:
            has_date = r["projected_stockout_date"] is not None
            assert has_date == (r["main_status"] == config.STATUS_RISK)


# ---------------------------------------------------------------------------
# Missing and reconstructed data
# ---------------------------------------------------------------------------


def test_1_june_not_enough_history(all_results):
    result = all_results["2026-06-01"]
    assert result["status_counts"][config.STATUS_NOT_ASSESSABLE] == 160
    for r in result["rows"]:
        assert r["average_daily_demand"] is None
        assert r["days_of_cover"] is None
        assert r["target_stock"] is None
        assert r["projection"] == []
        assert r["reason"] == (
            "Not Assessable: not enough demand history. 1 valid demand observation "
            "in the last 30 days; at least 10 are needed in the last 14 days or 20 "
            "in the last 30 days."
        )


def test_21_september_d07_missing_inventory_rows(all_results):
    result = all_results["2026-09-21"]
    d07 = [r for r in result["rows"] if r["depot_id"] == "D07"]
    assert len(d07) == 20
    for r in d07:
        # Values that come only from D's own row are null (never 0).
        for field in ["closing_stock", "units_demanded", "units_sold", "unmet_demand",
                      "unmet_demand_rate_pct", "days_of_cover", "target_stock",
                      "excess_stock", "cover_to_shelf_life_pct",
                      "projected_stockout_date", "severity"]:
            assert r[field] is None, field
        assert r["closing_source"] == config.CLOSING_MISSING_RECORD
        assert r["potential_shelf_life_exposure"] is False
        assert r["projection"] == []
        assert r["main_status"] == config.STATUS_NOT_ASSESSABLE
        assert config.WARN_MISSING_RECORD in r["data_quality_warnings"]
        assert "no inventory row" in r["reason"]
        # Values that do not depend on D's row still have values.
        assert isinstance(r["average_daily_demand"], float)
        assert r["demand_window_days"] == 14
        assert r["demand_observation_count"] == 13
        assert r["risk_horizon_days"] == 6
        assert r["shelf_life_days"] is not None and r["sku_name"]
        assert r["city"] == "Indore"

    capacity = _depot(result, "D07")
    assert capacity["capacity_status"] == config.CAPACITY_INCOMPLETE
    assert capacity["missing_sku_count"] == 20
    assert capacity["known_closing_stock"] is None
    assert capacity["capacity_utilisation_pct"] is None


def test_21_september_d07_s014_lists_po001946_as_due_today(all_results):
    r = _row(all_results["2026-09-21"], "D07", "S014")
    po_ids = {o["po_id"]: o for o in r["overdue_orders"]}
    assert po_ids["PO001946"]["overdue_label"] == config.OVERDUE_DUE_TODAY
    assert po_ids["PO001946"]["days_overdue"] == 0


def test_15_september_d05_s006_reconstructed(all_results):
    result = all_results["2026-09-15"]
    r = _row(result, "D05", "S006")
    assert r["closing_source"] == config.CLOSING_RECONSTRUCTED
    assert r["closing_stock"] == 295
    assert r["data_quality_warnings"] == [config.WARN_RECONSTRUCTED]
    capacity = _depot(result, "D05")
    assert capacity["capacity_status"] == config.CAPACITY_COMPLETE
    assert capacity["reconstructed_sku_count"] == 1
    # Raw CSV: D05/S006 is the only blank, rebuildable closing stock on 15 Sep.
    assert result["data_quality"]["reconstructed_closing_rows_on_date"] == 1


def test_observed_rows_have_no_warnings_on_30_november(all_results):
    for r in all_results["2026-11-30"]["rows"]:
        assert r["closing_source"] == config.CLOSING_OBSERVED
        assert r["data_quality_warnings"] == []


# ---------------------------------------------------------------------------
# Depot capacity
# ---------------------------------------------------------------------------


def test_30_november_capacity_complete_and_calculated(clean_data, all_results):
    result = all_results["2026-11-30"]
    capacities = clean_data.depots.set_index("depot_id")["storage_capacity_units"]
    for depot in result["depots"]:
        stock = sum(r["closing_stock"] for r in result["rows"]
                    if r["depot_id"] == depot["depot_id"])
        assert depot["capacity_status"] == config.CAPACITY_COMPLETE
        assert depot["missing_sku_count"] == 0
        assert depot["known_closing_stock"] == stock
        assert depot["capacity_utilisation_pct"] == pytest.approx(
            stock / capacities[depot["depot_id"]] * 100
        )


def _classified(rows):
    """A tiny classified-like frame: (depot, sku, closing_stock, closing_source)."""
    frame = pd.DataFrame(rows, columns=["depot_id", "sku_id", "closing_stock",
                                        "closing_source"])
    frame["closing_stock"] = pd.array(frame["closing_stock"].tolist(), dtype="Int64")
    return frame.set_index(["depot_id", "sku_id"])


DEPOTS = pd.DataFrame(
    [{"depot_id": "D01", "city": "Mumbai", "region": "West",
      "storage_capacity_units": 1000, "replenishment_lead_time_days": 3}]
)


def test_capacity_with_no_known_stock_is_null_not_zero():
    frame = _classified([("D01", "S001", None, config.CLOSING_MISSING_RECORD),
                         ("D01", "S002", None, config.CLOSING_UNAVAILABLE)])
    [cap] = analysis.depot_capacity(frame, DEPOTS)
    assert cap["known_closing_stock"] is None
    assert cap["missing_sku_count"] == 2
    assert cap["capacity_status"] == config.CAPACITY_INCOMPLETE
    assert cap["capacity_utilisation_pct"] is None


def test_capacity_incomplete_even_with_reconstructed_skus():
    frame = _classified([("D01", "S001", 100, config.CLOSING_RECONSTRUCTED),
                         ("D01", "S002", None, config.CLOSING_MISSING_RECORD)])
    [cap] = analysis.depot_capacity(frame, DEPOTS)
    assert cap["known_closing_stock"] == 100
    assert cap["reconstructed_sku_count"] == 1
    assert cap["missing_sku_count"] == 1
    assert cap["capacity_status"] == config.CAPACITY_INCOMPLETE
    assert cap["capacity_utilisation_pct"] is None


def test_capacity_complete_includes_reconstructed_stock():
    frame = _classified([("D01", "S001", 100, config.CLOSING_RECONSTRUCTED),
                         ("D01", "S002", 150, config.CLOSING_OBSERVED)])
    [cap] = analysis.depot_capacity(frame, DEPOTS)
    assert cap["known_closing_stock"] == 250
    assert cap["capacity_status"] == config.CAPACITY_COMPLETE
    assert cap["capacity_utilisation_pct"] == pytest.approx(25.0)


# ---------------------------------------------------------------------------
# Warnings (P4-4)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "source, conflict, mismatch, expected",
    [
        (config.CLOSING_OBSERVED, False, False, []),
        (config.CLOSING_MISSING_RECORD, False, False, [config.WARN_MISSING_RECORD]),
        (config.CLOSING_RECONSTRUCTED, False, False, [config.WARN_RECONSTRUCTED]),
        (config.CLOSING_UNAVAILABLE, False, False, [config.WARN_CLOSING_UNAVAILABLE]),
        (pd.NA, True, False, [config.WARN_CONFLICT]),
        (config.CLOSING_OBSERVED, False, True, [config.WARN_IDENTITY_MISMATCH]),
    ],
)
def test_row_warnings(source, conflict, mismatch, expected):
    assert analysis.row_warnings(source, conflict, mismatch) == expected


# ---------------------------------------------------------------------------
# Made-up data through analyze_date: conflict and identity mismatch
# ---------------------------------------------------------------------------


@pytest.fixture
def mini_result(mini_data_dir):
    """Mini files with a conflict for D01/S001 and an identity mismatch for D02/S001.

    The rows are written into the temporary mini inventory CSV, so they go
    through load_and_clean exactly like the real data.
    """
    (mini_data_dir / config.INVENTORY_FILE).write_text(
        "date,depot_id,sku_id,opening_stock,units_received,units_demanded,units_sold,closing_stock\n"
        "2026-06-01,D01,S001,100,0,10,10,90\n"
        "2026-06-01,D01,S001,100,0,10,10,85\n"   # same key, different closing: conflict
        "2026-06-01,D02,S001,50,0,5,5,40\n"      # 50 + 0 - 5 = 45, not 40
    )
    return analysis.analyze_date(load_and_clean(mini_data_dir), "2026-06-01")


def test_conflicting_rows_in_full_result(mini_result):
    r = _row(mini_result, "D01", "S001")
    assert r["main_status"] == config.STATUS_NOT_ASSESSABLE
    assert r["closing_source"] is None                         # P4-5
    assert r["closing_stock"] is None
    assert r["data_quality_warnings"] == [config.WARN_CONFLICT]
    assert r["reason"].startswith("Not Assessable: conflicting inventory rows")
    assert mini_result["data_quality"]["conflicting_keys"] == 1  # dataset total (P4-6)
    capacity = _depot(mini_result, "D01")
    assert capacity["missing_sku_count"] == 1
    assert capacity["known_closing_stock"] is None
    json.dumps(mini_result, allow_nan=False)


def test_identity_mismatch_warning_in_full_result(mini_result):
    r = _row(mini_result, "D02", "S001")
    assert r["closing_stock"] == 40                    # observed value is not overwritten
    assert r["data_quality_warnings"] == [config.WARN_IDENTITY_MISMATCH]


# ---------------------------------------------------------------------------
# Order lists on 30 November
# ---------------------------------------------------------------------------


def test_30_november_order_lists(clean_data, all_results):
    result = all_results["2026-11-30"]
    source = clean_data.purchase_orders.set_index("po_id").loc["PO000834"]
    d03 = _row(result, "D03", "S017")
    [listed] = [o for o in d03["planned_receipts"] if o["po_id"] == "PO000834"]
    assert listed == {"po_id": "PO000834", "expected_arrival_date": "2026-12-01",
                      "quantity": int(source["quantity"])}
    assert int(source["quantity"]) == 96

    d01 = _row(result, "D01", "S004")
    [order] = [o for o in d01["overdue_orders"] if o["po_id"] == "PO000059"]
    assert order["days_overdue"] == 22
    assert order["overdue_label"] == config.OVERDUE_LATE_LONG

    planned = [o for r in result["rows"] for o in r["planned_receipts"]]
    overdue = [o for r in result["rows"] for o in r["overdue_orders"]]
    assert len(planned) == 51 and len(overdue) == 10


def test_planned_receipts_beyond_horizon_still_listed(all_results):
    found = False
    for result in all_results.values():
        for r in result["rows"]:
            if not r["projection"]:
                continue
            last_day = r["projection"][-1]["date"]
            if any(o["expected_arrival_date"] > last_day for o in r["planned_receipts"]):
                found = True
    assert found


# ---------------------------------------------------------------------------
# Reason text
# ---------------------------------------------------------------------------


def test_30_november_reasons_name_the_numbers(all_results):
    result = all_results["2026-11-30"]
    assert _row(result, "D01", "S004")["reason"] == (
        "Stockout (Critical): 50 units of demand were not met on 2026-11-30 "
        "(demanded 50, sold 0). Closing stock is 0."
    )
    risk = _row(result, "D01", "S012")["reason"]
    assert risk.startswith("Stockout Risk: closing stock 99 at an average daily demand of 44.14")
    assert "2026-12-03" in risk and "5-day risk horizon" in risk
    assert "Planned receipts are not guaranteed." in risk
    over = _row(result, "D05", "S013")["reason"]
    assert over.startswith("Overstock (High): 70.4 days of cover (closing 945")
    assert "542.14 units" in over and "730-day stated shelf life" in over


def _reason_input(**changes):
    """A Healthy-like row dict for testing reason_text directly."""
    r = {
        "main_status": config.STATUS_HEALTHY, "severity": pd.NA,
        "closing_stock": 100, "closing_source": config.CLOSING_OBSERVED,
        "units_demanded": 10, "units_sold": 10, "unmet_demand": 0,
        "average_daily_demand": 10.0, "days_of_cover": 10.0, "target_stock": 300.0,
        "excess_stock": 0.0, "cover_to_shelf_life_pct": 5.0, "shelf_life_days": 200,
        "potential_shelf_life_exposure": False, "risk_horizon_days": 5,
        "projected_stockout_date": pd.NaT, "projection": [], "has_conflict": False,
        "demand_observation_count": 14,
    }
    r.update(changes)
    return r


def test_reason_stockout_high_with_and_without_known_unmet():
    known = _reason_input(main_status=config.STATUS_STOCKOUT,
                          severity=config.SEVERITY_HIGH, closing_stock=0)
    assert analysis.reason_text(known, "2026-06-20") == (
        "Stockout (High): closing stock is 0. No unmet demand was recorded."
    )
    unknown = _reason_input(main_status=config.STATUS_STOCKOUT,
                            severity=config.SEVERITY_HIGH, closing_stock=0,
                            unmet_demand=pd.NA)
    assert analysis.reason_text(unknown, "2026-06-20") == (
        "Stockout (High): closing stock is 0. "
        "Unmet demand is not available for this date."           # P4-7
    )


@pytest.mark.parametrize("count, expected", [
    (1, "1 valid demand observation in the last 30 days"),
    (0, "0 valid demand observations in the last 30 days"),
    (19, "19 valid demand observations in the last 30 days"),
])
def test_reason_not_enough_history_singular_and_plural(count, expected):
    r = _reason_input(main_status=config.STATUS_NOT_ASSESSABLE,
                      average_daily_demand=pd.NA, days_of_cover=pd.NA,
                      demand_observation_count=count)
    assert expected in analysis.reason_text(r, "2026-06-20")


def test_reason_not_assessable_zero_add():
    r = _reason_input(main_status=config.STATUS_NOT_ASSESSABLE,
                      average_daily_demand=0.0, days_of_cover=pd.NA)
    assert "average daily demand is 0" in analysis.reason_text(r, "2026-06-20")


def test_reason_not_assessable_names_the_unknown_input():
    r = _reason_input(main_status=config.STATUS_NOT_ASSESSABLE, unmet_demand=pd.NA)
    assert analysis.reason_text(r, "2026-06-20") == (
        "Not Assessable: stockout cannot be determined because unmet demand "
        "is not available for 2026-06-20."
    )
    r = _reason_input(main_status=config.STATUS_NOT_ASSESSABLE, closing_stock=pd.NA,
                      closing_source=config.CLOSING_UNAVAILABLE, unmet_demand=pd.NA)
    assert "closing stock and unmet demand are not available" in analysis.reason_text(
        r, "2026-06-20"
    )


def test_reason_overstock_mentions_shelf_life_exposure_only_when_true():
    base = dict(main_status=config.STATUS_OVERSTOCK, severity=config.SEVERITY_HIGH,
                days_of_cover=100.0, cover_to_shelf_life_pct=125.0, shelf_life_days=80)
    assert analysis.reason_text(
        _reason_input(**base, potential_shelf_life_exposure=True), "2026-06-20"
    ).endswith("Potential shelf-life exposure.")
    assert "exposure" not in analysis.reason_text(_reason_input(**base), "2026-06-20")


# ---------------------------------------------------------------------------
# Data-quality block
# ---------------------------------------------------------------------------


def test_30_november_data_quality_block(all_results):
    assert all_results["2026-11-30"]["data_quality"] == {
        "exact_duplicate_rows_removed_total": 15,
        "exact_duplicate_rows_on_date": 1,
        "conflicting_keys": 0,
        "reconstructed_closing_rows_on_date": 0,
    }


# ---------------------------------------------------------------------------
# Leakage: future data must not change the full result
# ---------------------------------------------------------------------------

LEAKAGE_DATES = ["2026-06-01", "2026-09-15", "2026-09-20", "2026-09-21",
                 "2026-09-22", "2026-09-23", "2026-11-30"]


def _orders_as_known_on(orders: pd.DataFrame, day: str) -> pd.DataFrame:
    """Built independently of the code under test."""
    d = pd.Timestamp(day)
    known = orders[orders["order_date"] <= d].copy()
    known.loc[known["actual_arrival_date"] > d, "actual_arrival_date"] = pd.NaT
    return known


@pytest.mark.parametrize("day", LEAKAGE_DATES)
def test_truncated_inventory_gives_same_full_result(clean_data, all_results, day):
    cut = clean_data.inventory[clean_data.inventory["date"] <= pd.Timestamp(day)]
    assert analysis.analyze_date(replace(clean_data, inventory=cut), day) == all_results[day]


@pytest.mark.parametrize("day", LEAKAGE_DATES)
def test_truncated_inventory_and_known_orders_give_same_full_result(
    clean_data, all_results, day
):
    cut = clean_data.inventory[clean_data.inventory["date"] <= pd.Timestamp(day)]
    known = _orders_as_known_on(clean_data.purchase_orders, day)
    data = replace(clean_data, inventory=cut, purchase_orders=known)
    assert analysis.analyze_date(data, day) == all_results[day]


def test_source_csvs_unchanged_after_analysis(clean_data):
    before = file_checksums(config.DATA_DIR)
    analysis.analyze_date(clean_data, "2026-11-30")
    assert file_checksums(config.DATA_DIR) == before
