"""Phase 2: purchase-order evaluation as of the analysis date."""

from __future__ import annotations

import pandas as pd
import pytest

from app import config, demand
from app import purchase_orders as po

D = "2026-07-15"


def _orders(rows: list[tuple]) -> pd.DataFrame:
    """rows: (po_id, order_date, expected, actual or None, quantity)."""
    df = pd.DataFrame(
        [
            {
                "po_id": r[0],
                "depot_id": "D01",
                "sku_id": "S001",
                "order_date": r[1],
                "expected_arrival_date": r[2],
                "actual_arrival_date": r[3],
                "quantity": r[4],
            }
            for r in rows
        ]
    )
    for col in ["order_date", "expected_arrival_date", "actual_arrival_date"]:
        df[col] = pd.to_datetime(df[col], format="%Y-%m-%d")
    df["quantity"] = df["quantity"].astype("Int64")
    return df


def _status(classified: pd.DataFrame, po_id: str) -> str:
    return classified.set_index("po_id").loc[po_id, "po_status"]


# ---------------------------------------------------------------------------
# The five purchase-order cases (synthetic)
# ---------------------------------------------------------------------------


FIVE_CASES = _orders(
    [
        ("FUTURE", "2026-07-16", "2026-07-19", None, 100),            # ordered after D
        ("ARRIVED", "2026-07-10", "2026-07-13", "2026-07-14", 200),   # arrived by D
        ("PLANNED", "2026-07-14", "2026-07-17", None, 300),           # expected after D
        ("OVERDUE", "2026-07-10", "2026-07-13", None, 400),           # expected by D, no arrival
        ("LATE_ACTUAL", "2026-07-10", "2026-07-14", "2026-07-16", 500),  # arrives after D
    ]
)


def test_order_placed_after_d_is_excluded():
    classified = po.classify_orders(FIVE_CASES, D)
    assert "FUTURE" not in set(classified["po_id"])
    assert po.count_orders_not_yet_placed(FIVE_CASES, D) == 1


def test_arrived_order_is_reported_but_not_a_receipt():
    classified = po.classify_orders(FIVE_CASES, D)
    assert _status(classified, "ARRIVED") == config.PO_ARRIVED
    assert "ARRIVED" not in set(po.planned_receipts(classified)["po_id"])


def test_planned_order_is_on_its_expected_date():
    classified = po.classify_orders(FIVE_CASES, D)
    assert _status(classified, "PLANNED") == config.PO_PLANNED
    receipts = po.planned_receipts_by_date(classified)
    assert receipts.to_dict("records") == [
        {"depot_id": "D01", "sku_id": "S001",
         "expected_arrival_date": pd.Timestamp("2026-07-17"), "quantity": 300}
    ]


def test_overdue_order_is_not_a_receipt():
    classified = po.classify_orders(FIVE_CASES, D)
    assert _status(classified, "OVERDUE") == config.PO_OVERDUE
    assert "OVERDUE" not in set(po.planned_receipts(classified)["po_id"])
    overdue = po.overdue_orders(classified).set_index("po_id")
    assert overdue.loc["OVERDUE", "days_overdue"] == 2
    assert overdue.loc["OVERDUE", "overdue_label"] == "Late 1-2 days"


def test_actual_arrival_after_d_is_ignored():
    classified = po.classify_orders(FIVE_CASES, D)
    late = classified.set_index("po_id").loc["LATE_ACTUAL"]
    # Expected 14 July, actual 16 July (after D): on 15 July it is overdue, not arrived.
    assert late["po_status"] == config.PO_OVERDUE
    assert pd.isna(late["actual_arrival_date"])  # future date not exposed
    assert late["days_overdue"] == 1
    assert late["expected_arrival_date"] == pd.Timestamp("2026-07-14")  # not moved


def test_classify_does_not_change_the_input():
    before = FIVE_CASES.copy()
    po.classify_orders(FIVE_CASES, D)
    pd.testing.assert_frame_equal(FIVE_CASES, before)


def test_arrival_exactly_on_d_counts_as_arrived():
    orders = _orders([("X", "2026-07-10", "2026-07-15", "2026-07-15", 10)])
    assert _status(po.classify_orders(orders, D), "X") == config.PO_ARRIVED


def test_order_placed_on_d_is_known():
    orders = _orders([("X", "2026-07-15", "2026-07-18", None, 10)])
    assert _status(po.classify_orders(orders, D), "X") == config.PO_PLANNED


def test_planned_receipts_include_dates_beyond_any_horizon():
    orders = _orders([("FAR", "2026-07-14", "2026-08-30", None, 10)])
    receipts = po.planned_receipts(po.classify_orders(orders, D))
    assert receipts["po_id"].tolist() == ["FAR"]


def test_same_date_receipts_are_summed():
    orders = _orders([
        ("A", "2026-07-14", "2026-07-17", None, 10),
        ("B", "2026-07-15", "2026-07-17", None, 15),
        ("C", "2026-07-15", "2026-07-18", None, 5),
    ])
    receipts = po.planned_receipts_by_date(po.classify_orders(orders, D))
    assert receipts["quantity"].tolist() == [25, 5]


# ---------------------------------------------------------------------------
# Overdue labels
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "days, label",
    [(0, "Due today"), (1, "Late 1-2 days"), (2, "Late 1-2 days"),
     (3, "Late more than 2 days"), (22, "Late more than 2 days")],
)
def test_overdue_label_boundaries(days, label):
    assert po.overdue_label(days) == label


# ---------------------------------------------------------------------------
# Real data: PO001946 and PO000834
# ---------------------------------------------------------------------------


def _real_order(clean_data, day: str, po_id: str) -> pd.Series:
    return po.classify_orders(clean_data.purchase_orders, day).set_index("po_id").loc[po_id]


def test_po001946_on_20_september_is_planned_for_21_september(clean_data):
    order = _real_order(clean_data, "2026-09-20", "PO001946")
    assert order["po_status"] == config.PO_PLANNED
    assert pd.isna(order["actual_arrival_date"])  # 22 Sep is not used
    receipts = po.planned_receipts(po.classify_orders(clean_data.purchase_orders, "2026-09-20"))
    row = receipts.set_index("po_id").loc["PO001946"]
    assert row["expected_arrival_date"] == pd.Timestamp("2026-09-21")
    assert row["quantity"] == 220


def test_po001946_on_21_september_is_overdue_due_today(clean_data):
    order = _real_order(clean_data, "2026-09-21", "PO001946")
    assert order["po_status"] == config.PO_OVERDUE
    assert order["days_overdue"] == 0
    assert order["overdue_label"] == "Due today"
    receipts = po.planned_receipts(po.classify_orders(clean_data.purchase_orders, "2026-09-21"))
    assert "PO001946" not in set(receipts["po_id"])


def test_po001946_on_22_september_is_arrived(clean_data):
    order = _real_order(clean_data, "2026-09-22", "PO001946")
    assert order["po_status"] == config.PO_ARRIVED
    assert order["actual_arrival_date"] == pd.Timestamp("2026-09-22")


def test_d07_has_no_inventory_rows_on_21_and_22_september(clean_data):
    inv = clean_data.inventory
    for day in ["2026-09-21", "2026-09-22"]:
        rows = inv[(inv["depot_id"] == "D07") & (inv["date"] == pd.Timestamp(day))]
        assert rows.empty


def test_po000834_is_planned_on_1_december(clean_data):
    order = _real_order(clean_data, "2026-11-30", "PO000834")
    assert order["po_status"] == config.PO_PLANNED
    assert order["expected_arrival_date"] == pd.Timestamp("2026-12-01")


# ---------------------------------------------------------------------------
# 30 November acceptance checks
# ---------------------------------------------------------------------------


def test_30_november_bucket_counts(clean_data):
    classified = po.classify_orders(clean_data.purchase_orders, "2026-11-30")
    assert po.status_counts(classified) == {
        config.PO_ARRIVED: 2257,
        config.PO_PLANNED: 51,
        config.PO_OVERDUE: 10,
    }
    assert po.count_orders_not_yet_placed(clean_data.purchase_orders, "2026-11-30") == 0
    assert len(classified) == 2318
    assert len(po.planned_receipts(classified)) == 51


def test_30_november_overdue_orders_and_labels(clean_data):
    overdue = po.overdue_orders(po.classify_orders(clean_data.purchase_orders, "2026-11-30"))
    actual = {
        r.po_id: (r.depot_id, r.sku_id, int(r.quantity), int(r.days_overdue), r.overdue_label)
        for r in overdue.itertuples()
    }
    assert actual == {
        "PO000074": ("D01", "S005", 780, 0, "Due today"),
        "PO000181": ("D01", "S012", 456, 0, "Due today"),
        "PO001534": ("D06", "S005", 620, 0, "Due today"),
        "PO001649": ("D06", "S013", 144, 0, "Due today"),
        "PO001061": ("D04", "S013", 168, 1, "Late 1-2 days"),
        "PO001298": ("D05", "S009", 528, 1, "Late 1-2 days"),
        "PO002241": ("D08", "S014", 260, 1, "Late 1-2 days"),
        "PO000135": ("D01", "S009", 720, 4, "Late more than 2 days"),
        "PO000592": ("D02", "S020", 396, 8, "Late more than 2 days"),
        "PO000059": ("D01", "S004", 1068, 22, "Late more than 2 days"),
    }


def test_po_evaluation_does_not_change_closing_stock(clean_data):
    inv_before = clean_data.inventory.copy()
    po_before = clean_data.purchase_orders.copy()

    before = demand.day_snapshot(clean_data.inventory, "2026-11-30",
                                 clean_data.depot_ids, clean_data.sku_ids)
    po.classify_orders(clean_data.purchase_orders, "2026-11-30")
    after = demand.day_snapshot(clean_data.inventory, "2026-11-30",
                                clean_data.depot_ids, clean_data.sku_ids)

    pd.testing.assert_frame_equal(before, after)
    pd.testing.assert_frame_equal(clean_data.inventory, inv_before)
    pd.testing.assert_frame_equal(clean_data.purchase_orders, po_before)
