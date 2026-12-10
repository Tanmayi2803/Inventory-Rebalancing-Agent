"""Daily projected stock for one depot-SKU (blueprint section D, decision reference 5).

Approved rules:
  * Horizon: D+1 through D+(lead time + 2), inclusive. D itself is not re-projected (D3).
  * Forecast demand on every projected day = average daily demand (ADD) (D1).
  * Each day:  stock before receipt = previous end-of-day stock - forecast demand
               end-of-day stock     = stock before receipt + planned receipts that day
  * The trigger is checked on the stock BEFORE that day's receipt: <= 0 (D2).
  * Negative values are carried forward exactly as calculated (D4).
  * Only planned incoming orders are passed in. Arrived orders are already in
    closing stock and overdue orders are excluded (Phase 2).
"""

from __future__ import annotations

import pandas as pd

from app import config
from app.demand import to_timestamp


def risk_horizon_days(lead_time_days: int) -> int:
    """How many future days to project: lead time + 2-day buffer."""
    return int(lead_time_days) + config.RISK_BUFFER_DAYS


def project_stock(
    closing_stock,
    average_daily_demand,
    analysis_date,
    horizon_days: int,
    receipts_by_date: dict[pd.Timestamp, int],
) -> tuple[list[dict], pd.Timestamp | None]:
    """Project stock day by day from end of day D.

    Returns (daily rows, first day whose stock before receipt is <= 0 or None).
    Returns ([], None) when closing stock or ADD is unknown: no projection.

    Example: closing 50, ADD 30, 100 units expected on D+2
      D+1: before 20,  end 20
      D+2: before -10, end 90   -> first trigger day is D+2
    """
    if pd.isna(closing_stock) or pd.isna(average_daily_demand):
        return [], None

    start = to_timestamp(analysis_date)
    demand_per_day = float(average_daily_demand)
    stock = float(closing_stock)  # projected end-of-day stock on D = closing stock

    days = []
    first_trigger_day = None
    for offset in range(1, horizon_days + 1):
        day = start + pd.Timedelta(days=offset)
        receipts = int(receipts_by_date.get(day, 0))

        stock_before_receipt = stock - demand_per_day
        stock = stock_before_receipt + receipts

        days.append(
            {
                "date": day,
                "forecast_demand": demand_per_day,
                "planned_receipts": receipts,
                "stock_before_receipt": stock_before_receipt,
                "projected_eod_stock": stock,
            }
        )
        if first_trigger_day is None and stock_before_receipt <= 0:
            first_trigger_day = day

    return days, first_trigger_day
