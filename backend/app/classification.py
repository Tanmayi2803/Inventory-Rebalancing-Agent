"""Main status and severity for every depot-SKU on date D (blueprint F, decision reference 5, 7, 8).

Order of checks for one pair:                      first one wins, others skipped
  1. Conflicting rows on D                         -> Not Assessable (D9)
  2. Stockout true  (closing <= 0 OR unmet > 0)    -> Stockout, Critical or High
  3. Stockout unknown                              -> Not Assessable, risk not checked (D5)
  4. Stockout false, ADD unknown                   -> Not Assessable (D6)
  5. Stock before receipt <= 0 within the horizon  -> Stockout Risk, severity null (D2, D10)
  6. Days of cover unknown (ADD = 0)               -> Not Assessable (D7)
  7. Days of cover > 30                            -> Overstock, Low / Medium / High (D8)
  8. Otherwise                                     -> Healthy / Normal, severity null (D10)

projected_stockout_date is filled only for Stockout Risk rows (D11). A projection
is still produced whenever closing stock and ADD are known, for any status.
Comparisons use unrounded values.
"""

from __future__ import annotations

import pandas as pd

from app import config, demand, projection
from app import purchase_orders as po


# ---------------------------------------------------------------------------
# Small rules
# ---------------------------------------------------------------------------


def stockout_state(closing_stock, unmet_demand) -> bool | None:
    """True, False, or None when neither side of the condition is established."""
    closing_known = not pd.isna(closing_stock)
    unmet_known = not pd.isna(unmet_demand)

    if (closing_known and closing_stock <= 0) or (unmet_known and unmet_demand > 0):
        return True                                        # "known and" = short-circuit safety
    if closing_known and unmet_known:
        return False  # closing > 0 and unmet == 0
    return None


def stockout_severity(unmet_demand) -> str:
    """Critical when unmet demand is confirmed above 0, otherwise High."""
    if not pd.isna(unmet_demand) and unmet_demand > 0:
        return config.SEVERITY_CRITICAL
    return config.SEVERITY_HIGH


def overstock_severity(days_of_cover) -> str | None:
    """Low / Medium / High when days of cover > 30, else None (not Overstock)."""
    if pd.isna(days_of_cover) or days_of_cover <= config.OVERSTOCK_COVER_DAYS:
        return None
    if days_of_cover <= config.OVERSTOCK_LOW_MAX_DAYS:
        return config.SEVERITY_LOW
    if days_of_cover <= config.OVERSTOCK_MEDIUM_MAX_DAYS:
        return config.SEVERITY_MEDIUM
    return config.SEVERITY_HIGH


def classify_pair(
    closing_stock,
    unmet_demand,
    average_daily_demand,
    days_of_cover,
    has_conflict: bool,
    first_trigger_day,
) -> tuple[str, str | None, pd.Timestamp | None]:
    """Return (main_status, severity, projected_stockout_date) for one pair.

    first_trigger_day comes from projection.project_stock().
    """
    if has_conflict:
        return config.STATUS_NOT_ASSESSABLE, None, None

    state = stockout_state(closing_stock, unmet_demand)
    if state is True:
        return config.STATUS_STOCKOUT, stockout_severity(unmet_demand), None
    if state is None:
        return config.STATUS_NOT_ASSESSABLE, None, None

    # From here Stockout is false: closing stock is known and above 0.
    if pd.isna(average_daily_demand):
        return config.STATUS_NOT_ASSESSABLE, None, None
    if first_trigger_day is not None:
        return config.STATUS_RISK, None, first_trigger_day
    if pd.isna(days_of_cover):
        return config.STATUS_NOT_ASSESSABLE, None, None

    severity = overstock_severity(days_of_cover)
    if severity is not None:
        return config.STATUS_OVERSTOCK, severity, None
    return config.STATUS_HEALTHY, None, None


# ---------------------------------------------------------------------------
# Whole date
# ---------------------------------------------------------------------------


def _receipts_lookup(receipts_by_date: pd.DataFrame) -> dict:
    """{(depot_id, sku_id): {expected date: quantity}} for planned receipts."""
    lookup: dict = {}
    for r in receipts_by_date.itertuples(index=False):
        lookup.setdefault((r.depot_id, r.sku_id), {})[r.expected_arrival_date] = int(r.quantity)
    return lookup


def classify_date(
    inventory: pd.DataFrame,
    purchase_orders: pd.DataFrame,
    depots: pd.DataFrame,
    skus: pd.DataFrame,
    analysis_date,
    depot_ids: list[str],
    sku_ids: list[str],
) -> pd.DataFrame:
    """Phase 2 metrics plus projection, status and severity for all pairs on D.

    Added columns: risk_horizon_days, projection, projected_stockout_date,
    main_status, severity.
    """
    result = demand.demand_metrics_for_date(inventory, skus, analysis_date, depot_ids, sku_ids)   # Phase 2 numbers; FULL GRID built here

    orders = po.classify_orders(purchase_orders, analysis_date)      # PO state as of D (also redone in analysis.py)
    receipts = _receipts_lookup(po.planned_receipts_by_date(orders))
    lead_times = depots.set_index("depot_id")["replenishment_lead_time_days"]    # days for a reorder to arrive
 
    horizons, projections, stockout_dates, statuses, severities = [], [], [], [], []
    for (depot_id, sku_id), row in result.iterrows():
        horizon = projection.risk_horizon_days(lead_times[depot_id])  #if RH=6, sys checks for next 6 days for stockout
        days, first_trigger_day = projection.project_stock(            #builds day by day forecast
            row["closing_stock"],
            row["average_daily_demand"],
            analysis_date,
            horizon,                       #how many days to forecast
            receipts.get((depot_id, sku_id), {}),
        )
        status, severity, stockout_date = classify_pair(
            row["closing_stock"],
            row["unmet_demand"],
            row["average_daily_demand"],
            row["days_of_cover"],
            bool(row["has_conflict"]),
            first_trigger_day,
        )
        horizons.append(horizon)       # nullable int (7, not 7.0)
        projections.append(days)       # each cell = list of days
        stockout_dates.append(stockout_date)
        statuses.append(status)
        severities.append(severity)

    result["risk_horizon_days"] = pd.array(horizons, dtype="Int64")    #nullable integer type - allows missing
    result["projection"] = projections
    result["projected_stockout_date"] = pd.to_datetime(         # None -> NaT
        pd.Series(stockout_dates, index=result.index, dtype="object")
    )
    result["main_status"] = statuses
    result["severity"] = pd.array(severities, dtype="string")     # None -> pd.NA 
    return result


def status_counts(classified: pd.DataFrame) -> dict[str, int]:
    """Rows per main status. Always lists all five statuses."""
    counts = classified["main_status"].value_counts()
    return {status: int(counts.get(status, 0)) for status in config.ALL_STATUSES}
