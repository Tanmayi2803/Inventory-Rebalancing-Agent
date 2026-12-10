"""Phase 2: future information must not change a past result.

Two comparisons for each date D:

1. Blueprint J: demand metrics from the full inventory must equal demand
   metrics from inventory cut off at D (rows after D removed).
2. Added test: purchase-order results from the full order file must equal
   results from the order file as it was known on D (orders placed after D
   removed, actual arrival dates after D blanked). Testing only; no rule change.

30 November is a smoke test only: nothing in the files is dated after it.
"""

from __future__ import annotations

import pandas as pd
import pytest

from app import config, demand
from app import purchase_orders as po
from tests.conftest import file_checksums

LEAKAGE_DATES = [
    "2026-06-01",
    "2026-09-15",
    "2026-09-20",
    "2026-09-21",
    "2026-09-22",
    "2026-09-23",
    "2026-11-30",
]


def _metrics(clean_data, inventory, day):
    return demand.demand_metrics_for_date(
        inventory, clean_data.skus, day, clean_data.depot_ids, clean_data.sku_ids
    )


def _po_as_known_on(purchase_orders: pd.DataFrame, day: str) -> pd.DataFrame:
    """Built independently of the code under test."""
    d = pd.Timestamp(day)
    known = purchase_orders[purchase_orders["order_date"] <= d].copy()
    known.loc[known["actual_arrival_date"] > d, "actual_arrival_date"] = pd.NaT
    return known


@pytest.mark.parametrize("day", LEAKAGE_DATES)
def test_demand_metrics_ignore_later_inventory(clean_data, day):
    full = _metrics(clean_data, clean_data.inventory, day)
    truncated_inventory = clean_data.inventory[clean_data.inventory["date"] <= pd.Timestamp(day)]
    truncated = _metrics(clean_data, truncated_inventory, day)
    pd.testing.assert_frame_equal(full, truncated)


@pytest.mark.parametrize("day", LEAKAGE_DATES)
def test_po_results_ignore_later_orders_and_arrivals(clean_data, day):
    full = po.classify_orders(clean_data.purchase_orders, day)
    known = po.classify_orders(_po_as_known_on(clean_data.purchase_orders, day), day)
    pd.testing.assert_frame_equal(full, known)
    pd.testing.assert_frame_equal(po.planned_receipts(full), po.planned_receipts(known))
    pd.testing.assert_frame_equal(po.overdue_orders(full), po.overdue_orders(known))


def test_leakage_check_would_catch_future_rows():
    """Sanity check: changing a row after D really would change a naive result.

    Confirms the truncation comparison is not trivially equal on 20 September.
    """
    from tests.conftest import clean_fixture, row

    rows = [row(f"2026-09-{d:02d}", "D01", "S001", 100, 0, 10, 10, 90) for d in range(7, 21)]
    future = rows + [row("2026-09-21", "D01", "S001", 100, 0, 999, 10, 90)]
    with_future = demand.demand_window(clean_fixture(future), "2026-09-21", ["D01"], ["S001"])
    without = demand.demand_window(clean_fixture(rows), "2026-09-20", ["D01"], ["S001"])
    with_future_on_20 = demand.demand_window(clean_fixture(future), "2026-09-20", ["D01"], ["S001"])

    assert with_future.loc[("D01", "S001"), "average_daily_demand"] != 10  # 21 Sep row matters on 21 Sep
    pd.testing.assert_frame_equal(without, with_future_on_20)               # but not on 20 Sep


def test_po001946_differs_across_20_21_22_september(clean_data):
    statuses = [
        po.classify_orders(clean_data.purchase_orders, d).set_index("po_id").loc["PO001946", "po_status"]
        for d in ["2026-09-20", "2026-09-21", "2026-09-22"]
    ]
    assert statuses == [config.PO_PLANNED, config.PO_OVERDUE, config.PO_ARRIVED]


def test_source_csvs_unchanged_after_phase2(clean_data):
    before = file_checksums(config.DATA_DIR)
    for day in LEAKAGE_DATES:
        _metrics(clean_data, clean_data.inventory, day)
        po.classify_orders(clean_data.purchase_orders, day)
    assert file_checksums(config.DATA_DIR) == before
