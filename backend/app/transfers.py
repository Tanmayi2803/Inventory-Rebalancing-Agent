"""Phase 7 (stretch goal): transfer suggestions between depots.

Every rule here is an INITIAL ASSUMPTION approved for this project (T1-T8 in
config.py). The decision reference defines no transfer rules. Suggestions are
for planner review only: they never change a status, severity or any number
in the analysis result.

Inputs are the finished analysis result for date D (already free of future
data) plus two master tables: depot_transfers.csv (route lead time and cost)
and skus.csv (case size). Nothing else is read.

Steps:
  1. Receivers: Stockout or Stockout Risk rows with a known closing stock and
     a known 30-day target. Need = target - closing stock (T2, T3).
  2. Donors: the same SKU in Overstock at another depot. A donor gives at
     most its excess stock, so it keeps its 30-day target (T1).
  3. Candidate pairs are served in order: most urgent receiver first
     (Stockout Critical, Stockout High, then Stockout Risk by earliest
     projected stockout date), then the fastest route, then the cheapest,
     then depot IDs (T5).
  4. Quantity = whole cases, rounded down, of the smaller of the donor's
     remaining excess and the receiver's remaining need. Less than one case
     means no transfer (T4).
  5. Arrival = D + route lead time, labelled against the projected stockout
     date (T6). Planned receipts are not counted, only mentioned (T7).
Depot capacity is context only and is not used.
"""

from __future__ import annotations

import math
from datetime import date, timedelta

from app import config
from app.analysis import _fmt
from app.data_loader import CleanData

URGENCY = {
    (config.STATUS_STOCKOUT, config.SEVERITY_CRITICAL): 0,
    (config.STATUS_STOCKOUT, config.SEVERITY_HIGH): 1,
    (config.STATUS_RISK, None): 2,
}


def _receivers(rows: list[dict]) -> list[dict]:
    out = []
    for r in rows:
        if r["main_status"] not in config.TRANSFER_RECEIVER_STATUSES:
            continue
        if r["closing_stock"] is None or r["target_stock"] is None:
            continue   # need cannot be calculated; no suggestion
        need = r["target_stock"] - r["closing_stock"]
        if need > 0:
            out.append({"row": r, "need": need})
    return out


def _donors(rows: list[dict]) -> dict[tuple[str, str], dict]:
    return {
        (r["depot_id"], r["sku_id"]): {"row": r, "available": r["excess_stock"]}
        for r in rows
        if r["main_status"] in config.TRANSFER_DONOR_STATUSES
        and r["excess_stock"] is not None
        and r["excess_stock"] > 0
    }


def _planned_in_horizon(row: dict, day: date) -> list[dict]:
    last = (day + timedelta(days=row["risk_horizon_days"])).isoformat()
    return [p for p in row["planned_receipts"] if p["expected_arrival_date"] <= last]


def _order_text(po: dict) -> str:
    if po["overdue_label"] == config.OVERDUE_DUE_TODAY:
        timing = "due today, not yet received"
    else:
        n = po["days_overdue"]
        timing = f"{n} day{'' if n == 1 else 's'} late"
    return f"{po['po_id']} ({timing})"


def _reason(s: dict, receiver: dict, planned: list[dict]) -> str:
    sev = f" ({s['receiver_severity']})" if s["receiver_severity"] else ""
    parts = [
        f"Suggested transfer (initial assumption, for planner review): move "
        f"{s['quantity_units']} units ({s['cases']} cases of {s['case_size']}) of "
        f"{s['sku_id']} {s['sku_name']} from {s['from_depot_id']} {s['from_city']} "
        f"to {s['to_depot_id']} {s['to_city']}.",
        f"{s['from_depot_id']} {s['from_city']} is Overstock with "
        f"{_fmt(s['donor_excess_before'], 2)} units above its 30-day target and keeps "
        f"{_fmt(s['donor_excess_after'], 2)} units above target after this transfer.",
        f"{s['to_depot_id']} {s['to_city']} is {s['receiver_status']}{sev} with closing "
        f"stock {_fmt(s['receiver_closing_stock'], 2)} against a 30-day target of "
        f"{_fmt(s['receiver_target_stock'], 2)}; "
        f"{_fmt(s['receiver_need_after'], 2)} units of that need remain uncovered.",
    ]
    arrival = (
        f"Transfer lead time {s['transfer_lead_time_days']} "
        f"day{'' if s['transfer_lead_time_days'] == 1 else 's'}: arrives {s['arrival_date']}"
    )
    if s["timing"] == config.TIMING_IN_TIME:
        arrival += f", on or before the projected stockout date {s['projected_stockout_date']}."
    elif s["timing"] == config.TIMING_AFTER_STOCKOUT:
        arrival += f", after the projected stockout date {s['projected_stockout_date']}."
    else:
        arrival += "; the receiver is already in stockout."
    parts.append(arrival)
    parts.append(
        f"Cost {s['quantity_units']} x {_fmt(s['cost_per_unit_inr'], 2)} INR = "
        f"{_fmt(s['total_cost_inr'], 2)} INR."
    )
    for p in planned:
        parts.append(
            f"Planned receipt {p['po_id']} ({p['quantity']} units, expected "
            f"{p['expected_arrival_date']}) is not guaranteed and is not counted."
        )
    if receiver["overdue_orders"]:
        orders = ", ".join(_order_text(po) for po in receiver["overdue_orders"])
        verb = "is" if len(receiver["overdue_orders"]) == 1 else "are"
        parts.append(f"Overdue order {orders} {verb} not counted as stock.")
    return " ".join(parts)


def suggest_transfers(result: dict, data: CleanData) -> dict:
    """Transfer suggestions for one analysis result (initial assumptions T1-T8)."""
    day = date.fromisoformat(result["date"])
    rows = result["rows"]
    receivers = _receivers(rows)
    donors = _donors(rows)
    routes = data.transfers.set_index(["from_depot_id", "to_depot_id"])
    case_sizes = data.skus.set_index("sku_id")["case_size"]

    pairs = []
    for rec in receivers:
        r = rec["row"]
        for (donor_depot, sku), donor in donors.items():
            if sku != r["sku_id"] or donor_depot == r["depot_id"]:
                continue
            route = routes.loc[(donor_depot, r["depot_id"])]
            pairs.append({
                "receiver": rec,
                "donor": donor,
                "lead": int(route["transfer_lead_time_days"]),
                "cost": float(route["transfer_cost_per_unit_inr"]),
                "distance": float(route["distance_km"]),
                "key": (
                    URGENCY[(r["main_status"], r["severity"])],
                    r["projected_stockout_date"] or "",
                    int(route["transfer_lead_time_days"]),
                    float(route["transfer_cost_per_unit_inr"]),
                    r["depot_id"],
                    donor_depot,
                ),
            })
    pairs.sort(key=lambda p: p["key"])

    suggestions = []
    for p in pairs:
        r, d = p["receiver"]["row"], p["donor"]["row"]
        case = int(case_sizes[r["sku_id"]])
        cases = math.floor(min(p["donor"]["available"], p["receiver"]["need"]) / case)
        if cases < 1:
            continue
        qty = cases * case
        before = p["donor"]["available"]
        p["donor"]["available"] -= qty
        p["receiver"]["need"] -= qty
        arrival = day + timedelta(days=p["lead"])
        if r["main_status"] == config.STATUS_STOCKOUT:
            timing = config.TIMING_ALREADY_OUT
        elif arrival.isoformat() <= r["projected_stockout_date"]:
            timing = config.TIMING_IN_TIME
        else:
            timing = config.TIMING_AFTER_STOCKOUT
        s = {
            "rank": len(suggestions) + 1,
            "sku_id": r["sku_id"],
            "sku_name": r["sku_name"],
            "case_size": case,
            "cases": cases,
            "quantity_units": qty,
            "from_depot_id": d["depot_id"],
            "from_city": d["city"],
            "to_depot_id": r["depot_id"],
            "to_city": r["city"],
            "receiver_status": r["main_status"],
            "receiver_severity": r["severity"],
            "receiver_closing_stock": r["closing_stock"],
            "receiver_target_stock": r["target_stock"],
            "receiver_need_after": p["receiver"]["need"],
            "donor_days_of_cover": d["days_of_cover"],
            "donor_excess_before": before,
            "donor_excess_after": p["donor"]["available"],
            "transfer_lead_time_days": p["lead"],
            "arrival_date": arrival.isoformat(),
            "projected_stockout_date": r["projected_stockout_date"],
            "timing": timing,
            "distance_km": p["distance"],
            "cost_per_unit_inr": p["cost"],
            "total_cost_inr": qty * p["cost"],
        }
        s["reason"] = _reason(s, r, _planned_in_horizon(r, day))
        suggestions.append(s)

    return {
        "date": result["date"],
        "note": config.TRANSFER_ASSUMPTIONS_NOTE,
        "receivers_total": sum(
            1 for r in rows if r["main_status"] in config.TRANSFER_RECEIVER_STATUSES
        ),
        "receivers_with_same_sku_donor": len({
            (p["receiver"]["row"]["depot_id"], p["receiver"]["row"]["sku_id"]) for p in pairs
        }),
        "suggestions": suggestions,
    }
