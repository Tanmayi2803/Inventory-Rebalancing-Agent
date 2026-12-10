"""Purchase-order evaluation as of analysis date D (blueprint section E).

Rules, applied in this order:
  1. order_date > D                        -> not known on D, excluded
  2. actual arrival on or before D         -> arrived (already inside closing stock)
  3. expected arrival after D, no arrival  -> planned incoming (not guaranteed)
  4. expected arrival on/before D, no arrival -> overdue/unconfirmed

An actual arrival date AFTER D is invisible on D: it is blanked before any
rule runs, so it cannot mark an order arrived or change a past result.

Nothing here adds any quantity to closing stock. Arrived orders are only
reported; planned orders are listed with their expected date for the
projection in Phase 3; overdue orders are excluded from stock and receipts.
"""

from __future__ import annotations

import pandas as pd

from app import config
from app.demand import to_timestamp


def orders_known_on(purchase_orders: pd.DataFrame, analysis_date) -> pd.DataFrame:
    """The order file as it looked at end of day D.

    Drops orders placed after D and blanks actual arrival dates after D.
    """
    d = to_timestamp(analysis_date)
    known = purchase_orders[purchase_orders["order_date"] <= d].copy()
    arrived_by_d = known["actual_arrival_date"] <= d  # blank (NaT) -> False
    known["actual_arrival_date"] = known["actual_arrival_date"].where(arrived_by_d)
    return known.reset_index(drop=True)


def count_orders_not_yet_placed(purchase_orders: pd.DataFrame, analysis_date) -> int:
    """How many orders have an order date after D (unknown on D)."""
    return int((purchase_orders["order_date"] > to_timestamp(analysis_date)).sum())


def overdue_label(days_overdue: int) -> str:
    """Descriptive label only. Never says 'stuck' or 'in transit'."""
    if days_overdue == 0:
        return config.OVERDUE_DUE_TODAY
    if days_overdue <= 2:
        return config.OVERDUE_LATE_SHORT
    return config.OVERDUE_LATE_LONG


def classify_orders(purchase_orders: pd.DataFrame, analysis_date) -> pd.DataFrame:
    """Every order known on D, with its bucket.

    Added columns:
      po_status      "arrived", "planned_incoming" or "overdue_unconfirmed"
      days_overdue   D - expected arrival date (overdue orders only, else null)
      overdue_label  "Due today", "Late 1-2 days", "Late more than 2 days"
                     (overdue orders only, else null)

    actual_arrival_date in the result only shows arrivals on or before D.
    """
    d = to_timestamp(analysis_date)
    orders = orders_known_on(purchase_orders, d)

    arrived = orders["actual_arrival_date"].notna()
    planned = ~arrived & (orders["expected_arrival_date"] > d)
    overdue = ~arrived & ~planned  # expected on or before D, no arrival by D

    orders["po_status"] = config.PO_OVERDUE
    orders.loc[planned, "po_status"] = config.PO_PLANNED
    orders.loc[arrived, "po_status"] = config.PO_ARRIVED

    days = (d - orders["expected_arrival_date"]).dt.days
    orders["days_overdue"] = days.where(overdue).astype("Int64")
    orders["overdue_label"] = pd.Series(pd.NA, index=orders.index, dtype="string")
    orders.loc[overdue, "overdue_label"] = orders.loc[overdue, "days_overdue"].map(overdue_label)
    return orders


def status_counts(classified: pd.DataFrame) -> dict[str, int]:
    """Number of known orders in each bucket."""
    counts = classified["po_status"].value_counts()
    return {
        status: int(counts.get(status, 0))
        for status in (config.PO_ARRIVED, config.PO_PLANNED, config.PO_OVERDUE)
    }


def planned_receipts(classified: pd.DataFrame) -> pd.DataFrame:
    """Planned incoming orders, including ones expected beyond any horizon.

    Not available stock and not guaranteed to arrive.
    """
    columns = ["depot_id", "sku_id", "po_id", "expected_arrival_date", "quantity"]
    planned = classified[classified["po_status"] == config.PO_PLANNED]
    return planned[columns].sort_values(
        ["depot_id", "sku_id", "expected_arrival_date", "po_id"]
    ).reset_index(drop=True)


def planned_receipts_by_date(classified: pd.DataFrame) -> pd.DataFrame:
    """Total planned quantity per depot, SKU and expected arrival date.

    This is what the Phase 3 projection will add on each expected date.
    """
    return (
        planned_receipts(classified)
        .groupby(["depot_id", "sku_id", "expected_arrival_date"], as_index=False)["quantity"]
        .sum()
    )


def overdue_orders(classified: pd.DataFrame) -> pd.DataFrame:
    """Overdue/unconfirmed orders. Excluded from stock and from receipts."""
    columns = [
        "depot_id",
        "sku_id",
        "po_id",
        "order_date",
        "expected_arrival_date",
        "quantity",
        "days_overdue",
        "overdue_label",
    ]
    overdue = classified[classified["po_status"] == config.PO_OVERDUE]
    return overdue[columns].sort_values(
        ["days_overdue", "depot_id", "sku_id", "po_id"]
    ).reset_index(drop=True)
