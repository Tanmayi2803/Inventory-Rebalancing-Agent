"""The full end-of-day result for one date D (blueprint sections D and G).

analyze_date() takes the Phase 3 classification and adds what the API returns:
  * per-row reason text written by Python (Gemini never writes it);
  * per-row data-quality warnings (P4-4);
  * per-row planned receipts and overdue orders as known on D;
  * depot capacity context (it never changes a SKU's status);
  * the data-quality block and the status counts.

No calculation or classification is repeated here: numbers come from
Phases 2 and 3. Output values are plain Python types, ready for JSON:
unknown values are None (JSON null, never NaN or 0), dates are "YYYY-MM-DD",
and numbers are unrounded (P4-3). Only the reason text rounds, for reading.
* no calculations done *
"""

from __future__ import annotations       #handles newer type-hint features.

import numpy as np
import pandas as pd

from app import classification as cl      #phase 3: statuses
from app import config
from app import purchase_orders as po
from app.data_loader import CleanData
from app.demand import to_timestamp       #2026-11-30

# Decimal places used only inside the reason text (P4-3).
QUANTITY_DECIMALS = 2   # demand and stock    #33.456 - 33.46
DAYS_PCT_DECIMALS = 1   # days of cover and percentages  #14.27 - 14.3


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------


def _value(v):  #pandas/numpy value -> JSON-ready python value
    if isinstance(v, (list, dict)):              #asks if list or dict
        return v
    if v is None or pd.isna(v):                  # null
        return None
    if isinstance(v, pd.Timestamp):              #2026-11-30
        return v.date().isoformat()
    if isinstance(v, np.generic):                #parent of all numpy
        return v.item()                          #np - python
    return v


def _fmt(number, decimals: int) -> str:          #dec: int ->typehint
    """Round a number for reading: 21.0 -> '21', 33.456 -> '33.46'."""
    text = f"{float(number):.{decimals}f}"
    if "." in text:
        text = text.rstrip("0").rstrip(".")       #removes 0 from right end n '.'
    return "0" if text == "-0" else text          #-0.001 -> -0.00 -> -0 to 0


def _records(frame: pd.DataFrame, columns: list[str]) -> dict:    #a list of strings. #to dict
    """{(depot_id, sku_id): [ {column: value}, ... ]} keeping the frame's order."""
    lookup: dict = {}                     
    for record in frame.to_dict("records"):    #frame -> dict for lookup 1 dict per row
        key = (record["depot_id"], record["sku_id"])      #builds key as tuple (no change)
        lookup.setdefault(key, []).append({c: _value(record[c]) for c in columns})  #keep cols JSON safe #create if new n add
    return lookup


# ---------------------------------------------------------------------------
# Per-row warnings (P4-4)
# ---------------------------------------------------------------------------


def row_warnings(closing_source, has_conflict: bool, identity_mismatch: bool) -> list[str]:    #conflicts if 2diff same pairndate
    """Data-quality warning codes for one depot-SKU on D."""
    closing_source = _value(closing_source)  # a conflict pair has no source (P4-5)
    warnings = []
    if closing_source == config.CLOSING_MISSING_RECORD:
        warnings.append(config.WARN_MISSING_RECORD)
    if closing_source == config.CLOSING_RECONSTRUCTED:      #wasn't recorded directly but was worked out from other numbers
        warnings.append(config.WARN_RECONSTRUCTED)
    if closing_source == config.CLOSING_UNAVAILABLE:
        warnings.append(config.WARN_CLOSING_UNAVAILABLE)    #row present,closing stock empty n no rc so
    if has_conflict:
        warnings.append(config.WARN_CONFLICT)
    if identity_mismatch:
        warnings.append(config.WARN_IDENTITY_MISMATCH)
    return warnings                                                    # >1 warning can apply


def _identity_mismatch_pairs(inventory: pd.DataFrame, analysis_date) -> set:
    """Pairs whose row on D breaks opening + received - sold = closing.

    Conflicting rows are skipped: no closing stock is used for them, and they
    already carry the conflict warning.
    """
    on_day = inventory[(inventory["date"] == to_timestamp(analysis_date))
                       & inventory["identity_mismatch"] & ~inventory["has_conflict"]]    #TF
    return set(zip(on_day["depot_id"], on_day["sku_id"]))


# ---------------------------------------------------------------------------
# Depot capacity (context only)
# ---------------------------------------------------------------------------


def depot_capacity(classified: pd.DataFrame, depots: pd.DataFrame) -> list[dict]:  
    """Capacity context per depot from D's closing stock (observed or reconstructed).
    #classified: reuslt of phase 3
    * known_closing_stock: sum of known closing stock; None if none is known (never 0).
    * missing_sku_count: SKUs with no known closing stock (missing row,
      unavailable closing stock, or conflicting rows).
    * complete only when missing_sku_count is 0; utilisation only when complete.
    """
    result = []
    for depot in depots.sort_values("depot_id").to_dict("records"):
        rows = classified.xs(depot["depot_id"], level="depot_id")
        closing = rows["closing_stock"]
        known = closing.notna()
        missing = int((~known).sum())
        known_total = int(closing[known].sum()) if known.any() else None
        complete = missing == 0
        result.append(
            {
                "depot_id": depot["depot_id"],
                "city": depot["city"],
                "region": depot["region"],
                "storage_capacity_units": int(depot["storage_capacity_units"]),      #max cap
                "known_closing_stock": known_total,
                "reconstructed_sku_count": int(
                    (known & (rows["closing_source"] == config.CLOSING_RECONSTRUCTED)).sum()
                ),
                "missing_sku_count": missing,
                "capacity_status": (
                    config.CAPACITY_COMPLETE if complete else config.CAPACITY_INCOMPLETE
                ),
                "capacity_utilisation_pct": (
                    known_total / int(depot["storage_capacity_units"]) * 100
                    if complete else None
                ),
            }
        )
    return result


# ---------------------------------------------------------------------------
# Reason text (Python only)
# ---------------------------------------------------------------------------


def _q(x) -> str:
    return _fmt(x, QUANTITY_DECIMALS)


def _d(x) -> str:
    return _fmt(x, DAYS_PCT_DECIMALS)


def reason_text(r: dict, date_text: str) -> str:
    """One sentence naming the rule and the numbers used. Never decides status."""
    status = r["main_status"]
    closing = r["closing_stock"]
    unmet = r["unmet_demand"]
    add = r["average_daily_demand"]
    cover = r["days_of_cover"]
    horizon = r["risk_horizon_days"]

    if status == config.STATUS_STOCKOUT:
        closing_part = (
            f"Closing stock is {_q(closing)}." if not pd.isna(closing)
            else "Closing stock is not available for this date."
        )
        if r["severity"] == config.SEVERITY_CRITICAL:
            return (
                f"Stockout (Critical): {_q(unmet)} units of demand were not met on "
                f"{date_text} (demanded {_q(r['units_demanded'])}, sold "
                f"{_q(r['units_sold'])}). {closing_part}"
            )
        unmet_part = (
            "No unmet demand was recorded." if not pd.isna(unmet)
            else "Unmet demand is not available for this date."  # P4-7
        )
        return f"Stockout (High): closing stock is {_q(closing)}. {unmet_part}"

    if status == config.STATUS_RISK:
        trigger = r["projected_stockout_date"]
        day = next(p for p in r["projection"] if p["date"] == trigger)       #list of daily forecasts prepared by Phase 3
        return (
            f"Stockout Risk: closing stock {_q(closing)} at an average daily demand of "
            f"{_q(add)} is projected to reach {_q(day['stock_before_receipt'])} on "
            f"{trigger.date().isoformat()}, before that day's planned receipts, within "
            f"the {horizon}-day risk horizon. Planned receipts are not guaranteed."
        )

    if status == config.STATUS_OVERSTOCK:
        text = (
            f"Overstock ({r['severity']}): {_d(cover)} days of cover (closing "
            f"{_q(closing)} / average daily demand {_q(add)}) is above the "
            f"{config.OVERSTOCK_COVER_DAYS}-day threshold. Stock above the "
            f"{config.OVERSTOCK_COVER_DAYS}-day target of {_q(r['target_stock'])}: "
            f"{_q(r['excess_stock'])} units. Cover is "
            f"{_d(r['cover_to_shelf_life_pct'])}% of the {r['shelf_life_days']}-day "
            f"stated shelf life."
        )
        if r["potential_shelf_life_exposure"]:
            text += " Potential shelf-life exposure."   #may expire before selling
        return text

    if status == config.STATUS_HEALTHY:
        return (
            f"Healthy / Normal: no stockout, projected stock stays above 0 for the "
            f"{horizon}-day risk horizon, and {_d(cover)} days of cover is not above "
            f"{config.OVERSTOCK_COVER_DAYS}."
        )

    return _not_assessable_reason(r, date_text)


def _not_assessable_reason(r: dict, date_text: str) -> str:
    """Name the first missing input, in the same order as classify_pair."""
    if r["has_conflict"]:
        return (
            f"Not Assessable: conflicting inventory rows exist for {date_text}. "
            "They are not added together and neither one is chosen."
        )
    if cl.stockout_state(r["closing_stock"], r["unmet_demand"]) is None:
        if r["closing_source"] == config.CLOSING_MISSING_RECORD:
            return (
                f"Not Assessable: there is no inventory row for {date_text}, "
                "so stockout cannot be determined."
            )
        unknown = [
            name for name, v in (("closing stock", r["closing_stock"]),
                                 ("unmet demand", r["unmet_demand"]))
            if pd.isna(v)
        ]
        verb = "is" if len(unknown) == 1 else "are"
        return (
            f"Not Assessable: stockout cannot be determined because "
            f"{' and '.join(unknown)} {verb} not available for {date_text}."
        )
    if pd.isna(r["average_daily_demand"]):
        count = r["demand_observation_count"]
        noun = "observation" if count == 1 else "observations"
        return (
            f"Not Assessable: not enough demand history. "
            f"{count} valid demand {noun} in the last "
            f"{config.FALLBACK_WINDOW_DAYS} days; at least "
            f"{config.PRIMARY_MIN_OBSERVATIONS} are needed in the last "
            f"{config.PRIMARY_WINDOW_DAYS} days or {config.FALLBACK_MIN_OBSERVATIONS} "
            f"in the last {config.FALLBACK_WINDOW_DAYS} days."
        )
    return (
        "Not Assessable: average daily demand is 0, so days of cover cannot be "
        "calculated and overstock cannot be judged."
    )


# ---------------------------------------------------------------------------
# The full result for one date
# ---------------------------------------------------------------------------

ROW_NUMBER_FIELDS = [
    "closing_stock", "closing_source", "units_demanded", "units_sold",
    "unmet_demand", "unmet_demand_rate_pct", "average_daily_demand",
    "demand_window_days", "demand_observation_count", "days_of_cover",
    "target_stock", "excess_stock", "cover_to_shelf_life_pct",
    "potential_shelf_life_exposure",
]
PLANNED_RECEIPT_FIELDS = ["po_id", "expected_arrival_date", "quantity"]
OVERDUE_ORDER_FIELDS = [
    "po_id", "order_date", "expected_arrival_date", "quantity",
    "days_overdue", "overdue_label",
]


def analyze_date(data: CleanData, analysis_date) -> dict:      # MAIN: full API result for D
    """Everything the API returns for end of day D, as plain Python values."""
    d = to_timestamp(analysis_date)
    date_text = d.date().isoformat()

    classified = cl.classify_date(
        data.inventory, data.purchase_orders, data.depots, data.skus, d,
        data.depot_ids, data.sku_ids,
    )
    orders = po.classify_orders(data.purchase_orders, d)
    planned = _records(po.planned_receipts(orders), PLANNED_RECEIPT_FIELDS)
    overdue = _records(po.overdue_orders(orders), OVERDUE_ORDER_FIELDS)
    mismatched = _identity_mismatch_pairs(data.inventory, d)

    depots = data.depots.set_index("depot_id")
    skus = data.skus.set_index("sku_id")

    rows = []
    for (depot_id, sku_id), r in classified.iterrows():
        r = r.to_dict()                                         # Series -> dict (raw values)
        key = (depot_id, sku_id)
        row = {
            "depot_id": depot_id,
            "city": depots.at[depot_id, "city"],
            "region": depots.at[depot_id, "region"],
            "sku_id": sku_id,
            "sku_name": skus.at[sku_id, "sku_name"],
            "category": skus.at[sku_id, "category"],
            "shelf_life_days": _value(r["shelf_life_days"]),
            "main_status": r["main_status"],
            "severity": _value(r["severity"]),
        }
        row.update({f: _value(r[f]) for f in ROW_NUMBER_FIELDS})         # add all, JSON-safe
        row.update(
            {
                "consecutive_days_out": None,  # placeholder: open point 4
                "risk_horizon_days": _value(r["risk_horizon_days"]),
                "projected_stockout_date": _value(r["projected_stockout_date"]),
                "projection": [
                    {k: _value(v) for k, v in day.items()} for day in r["projection"]   # clean every value of every forecast day
                ],
                "planned_receipts": planned.get(key, []),        # none -> [] - known empty
                "overdue_orders": overdue.get(key, []),
                "reason": reason_text(r, date_text),             # uses RAW r
                "data_quality_warnings": row_warnings(
                    r["closing_source"], bool(r["has_conflict"]), key in mismatched
                ),
            }
        )
        rows.append(row)

    removed = data.duplicate_rows_removed
    return {
        "date": date_text,
        "status_counts": cl.status_counts(classified),
        "data_quality": {
            "exact_duplicate_rows_removed_total": len(removed),
            "exact_duplicate_rows_on_date": int((removed["date"] == d).sum()),
            "conflicting_keys": len(data.conflicting_keys),  # dataset total (P4-6), not just D
            "reconstructed_closing_rows_on_date": int(
                (classified["closing_source"] == config.CLOSING_RECONSTRUCTED).sum()
            ),
        },
        "depots": depot_capacity(classified, data.depots),
        "rows": rows,
    }
