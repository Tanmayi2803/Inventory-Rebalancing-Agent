"""Phase 3: future information must not change a past classification.

For each date D, classify_date on the full data must equal:
  (a) blueprint J: inventory cut off at D, purchase-order file left whole;
  (b) approved stronger check: inventory cut off at D AND the order file as
      known on D (orders placed after D removed, actual arrivals after D blanked).

30 November is a smoke test only: nothing in the files is dated after it.
"""

from __future__ import annotations

import pandas as pd
import pytest

from app import classification as cl
from app import config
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


def _classify(clean_data, inventory, orders, day):
    return cl.classify_date(
        inventory, orders, clean_data.depots, clean_data.skus, day,
        clean_data.depot_ids, clean_data.sku_ids,
    )


def _inventory_to(clean_data, day):
    return clean_data.inventory[clean_data.inventory["date"] <= pd.Timestamp(day)]


def _orders_as_known_on(orders: pd.DataFrame, day: str) -> pd.DataFrame:
    """Built independently of the code under test."""
    d = pd.Timestamp(day)
    known = orders[orders["order_date"] <= d].copy()
    known.loc[known["actual_arrival_date"] > d, "actual_arrival_date"] = pd.NaT
    return known


@pytest.mark.parametrize("day", LEAKAGE_DATES)
def test_truncated_inventory_gives_same_result(clean_data, day):
    full = _classify(clean_data, clean_data.inventory, clean_data.purchase_orders, day)
    cut = _classify(clean_data, _inventory_to(clean_data, day), clean_data.purchase_orders, day)
    pd.testing.assert_frame_equal(full, cut)


@pytest.mark.parametrize("day", LEAKAGE_DATES)
def test_truncated_inventory_and_known_orders_give_same_result(clean_data, day):
    full = _classify(clean_data, clean_data.inventory, clean_data.purchase_orders, day)
    known = _classify(
        clean_data,
        _inventory_to(clean_data, day),
        _orders_as_known_on(clean_data.purchase_orders, day),
        day,
    )
    pd.testing.assert_frame_equal(full, known)


def test_20_september_projection_uses_po001946_expected_date(clean_data):
    r = _classify(clean_data, clean_data.inventory, clean_data.purchase_orders,
                  "2026-09-20").loc[("D07", "S014")]
    first_day = r["projection"][0]
    assert first_day["date"] == pd.Timestamp("2026-09-21")   # expected date
    assert first_day["planned_receipts"] == 220
    assert all(d["planned_receipts"] == 0 for d in r["projection"][1:])  # not on 22 Sep


def test_21_september_po001946_overdue_and_d07_not_assessable(clean_data):
    day = "2026-09-21"
    orders = po.classify_orders(clean_data.purchase_orders, day).set_index("po_id")
    assert orders.loc["PO001946", "po_status"] == config.PO_OVERDUE

    r = _classify(clean_data, clean_data.inventory, clean_data.purchase_orders, day)
    d07_s014 = r.loc[("D07", "S014")]
    assert d07_s014["main_status"] == config.STATUS_NOT_ASSESSABLE
    assert d07_s014["projection"] == []


def test_22_september_arrival_not_turned_into_stock(clean_data):
    r = _classify(clean_data, clean_data.inventory, clean_data.purchase_orders,
                  "2026-09-22").loc[("D07", "S014")]
    assert r["main_status"] == config.STATUS_NOT_ASSESSABLE
    assert r["closing_source"] == config.CLOSING_MISSING_RECORD
    assert pd.isna(r["closing_stock"])
    assert r["projection"] == []


def test_source_csvs_unchanged_after_phase3(clean_data):
    before = file_checksums(config.DATA_DIR)
    for day in LEAKAGE_DATES:
        _classify(clean_data, clean_data.inventory, clean_data.purchase_orders, day)
    assert file_checksums(config.DATA_DIR) == before
