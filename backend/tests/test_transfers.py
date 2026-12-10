"""Phase 7 (stretch goal): transfer suggestions, initial assumptions T1-T8.

Made-up results test each rule on its own. The 30 November expectations were
worked out by hand from the approved analysis figures (see the comments), not
copied from the code's output.
"""

from __future__ import annotations

import copy
from dataclasses import replace
from types import SimpleNamespace

import pandas as pd
import pytest

from app import analysis, config
from app.analysis import analyze_date
from app.transfers import suggest_transfers

# ---------------------------------------------------------------------------
# Made-up data
# ---------------------------------------------------------------------------

ROUTES = [
    # from, to, distance, cost per unit, lead time
    ("D01", "D02", 100, 2.0, 1),
    ("D02", "D01", 100, 2.0, 1),
    ("D01", "D03", 300, 5.0, 3),
    ("D03", "D01", 300, 5.0, 3),
    ("D02", "D03", 200, 3.0, 2),
    ("D03", "D02", 200, 3.0, 2),
    ("D01", "D04", 150, 4.0, 1),
    ("D04", "D01", 150, 4.0, 1),
    ("D02", "D04", 150, 1.0, 1),
    ("D04", "D02", 150, 1.0, 1),
    ("D03", "D04", 150, 4.0, 1),
    ("D04", "D03", 150, 4.0, 1),
]


def fake_data(case_size: int = 10) -> SimpleNamespace:
    transfers = pd.DataFrame(ROUTES, columns=[
        "from_depot_id", "to_depot_id", "distance_km",
        "transfer_cost_per_unit_inr", "transfer_lead_time_days",
    ])
    skus = pd.DataFrame({"sku_id": ["S001", "S002"], "case_size": [case_size, case_size]})
    return SimpleNamespace(transfers=transfers, skus=skus)


def row(depot, status, severity=None, sku="S001", closing=0.0, target=100.0,
        excess=None, cover=None, stockout_date=None, horizon=5, planned=(), overdue=()):
    return {
        "depot_id": depot, "city": f"City{depot[-1]}", "sku_id": sku, "sku_name": "Item",
        "main_status": status, "severity": severity, "closing_stock": closing,
        "target_stock": target, "excess_stock": excess, "days_of_cover": cover,
        "projected_stockout_date": stockout_date, "risk_horizon_days": horizon,
        "planned_receipts": list(planned), "overdue_orders": list(overdue),
    }


def donor(depot, excess, sku="S001"):
    return row(depot, config.STATUS_OVERSTOCK, "Low", sku=sku, closing=200.0,
               excess=excess, cover=40.0)


def result(*rows, day="2026-01-10"):
    return {"date": day, "depots": [], "rows": list(rows)}


def suggestions(*rows, case_size=10):
    return suggest_transfers(result(*rows), fake_data(case_size))["suggestions"]


def moves(items):
    return [(s["from_depot_id"], s["to_depot_id"], s["quantity_units"]) for s in items]


# ---------------------------------------------------------------------------
# T1-T4: who gives, who receives, how much
# ---------------------------------------------------------------------------


def test_donor_gives_at_most_its_excess_in_whole_cases():
    out = suggestions(row("D02", "Stockout", "Critical", closing=0, target=500),
                      donor("D01", excess=57.0))
    assert moves(out) == [("D01", "D02", 50)]          # 57 -> 5 cases of 10
    assert out[0]["cases"] == 5
    assert out[0]["donor_excess_after"] == pytest.approx(7.0)


def test_receiver_gets_at_most_its_need():
    out = suggestions(row("D02", "Stockout", "Critical", closing=20, target=55),
                      donor("D01", excess=500.0))
    assert moves(out) == [("D01", "D02", 30)]          # need 35 -> 3 cases
    assert out[0]["receiver_need_after"] == pytest.approx(5.0)


def test_less_than_one_case_gives_no_suggestion():
    assert suggestions(row("D02", "Stockout", "Critical", target=500),
                       donor("D01", excess=9.99)) == []
    assert suggestions(row("D02", "Stockout", "Critical", closing=95, target=100),
                       donor("D01", excess=500.0)) == []


def test_only_same_sku_overstock_donors_and_flagged_receivers():
    out = suggestions(
        row("D02", "Stockout", "Critical", target=500),
        donor("D01", excess=100.0, sku="S002"),                       # other SKU
        row("D03", config.STATUS_HEALTHY, excess=None),               # not a donor
        row("D04", config.STATUS_NOT_ASSESSABLE, closing=None, target=None),
    )
    assert out == []
    out = suggestions(
        row("D02", config.STATUS_HEALTHY, closing=0, target=500),   # not a receiver
        row("D03", config.STATUS_NOT_ASSESSABLE, closing=0, target=500),
        donor("D01", excess=100.0),
    )
    assert out == []


def test_receiver_with_unknown_closing_or_target_is_skipped():
    assert suggestions(row("D02", "Stockout", "Critical", closing=None, target=500),
                       donor("D01", excess=100.0)) == []
    assert suggestions(row("D02", "Stockout", "High", closing=0, target=None),
                       donor("D01", excess=100.0)) == []


# ---------------------------------------------------------------------------
# T5: order of service
# ---------------------------------------------------------------------------


def test_most_urgent_receiver_first_even_on_a_slower_route():
    out = suggestions(
        row("D02", "Stockout Risk", target=200, stockout_date="2026-01-12"),   # route 1 day
        row("D03", "Stockout", "High", target=200),                            # route 3 days
        row("D04", "Stockout", "Critical", target=200),                        # route 1 day
        donor("D01", excess=1000.0),                                           # enough for all
    )
    assert [s["to_depot_id"] for s in out] == ["D04", "D03", "D02"]
    assert [s["rank"] for s in out] == [1, 2, 3]


def test_earlier_projected_stockout_first_then_faster_then_cheaper():
    out = suggestions(
        row("D03", "Stockout Risk", target=60, stockout_date="2026-01-13"),
        row("D02", "Stockout Risk", target=60, stockout_date="2026-01-12"),
        donor("D01", excess=1000.0),
    )
    assert [s["to_depot_id"] for s in out] == ["D02", "D03"]
    # Same urgency and date: D02 (1 day) before D03 (3 days).
    out = suggestions(
        row("D03", "Stockout Risk", target=60, stockout_date="2026-01-14"),
        row("D02", "Stockout Risk", target=60, stockout_date="2026-01-14"),
        donor("D01", excess=1000.0),
    )
    assert [s["to_depot_id"] for s in out] == ["D02", "D03"]
    # Same lead time from two donors: cheaper route first (D02->D04 costs 1.0, D01->D04 4.0).
    out = suggestions(
        row("D04", "Stockout", "Critical", target=30),
        donor("D01", excess=100.0),
        donor("D02", excess=100.0),
    )
    assert moves(out) == [("D02", "D04", 30)]


def test_shared_donor_serves_second_receiver_from_the_remainder():
    out = suggestions(
        row("D02", "Stockout", "Critical", target=70),
        row("D04", "Stockout", "High", target=70),
        donor("D01", excess=100.0),
    )
    assert moves(out) == [("D01", "D02", 70), ("D01", "D04", 30)]
    assert out[1]["donor_excess_before"] == pytest.approx(30.0)
    assert out[1]["donor_excess_after"] == pytest.approx(0.0)


def test_receiver_can_be_topped_up_by_a_second_donor():
    out = suggestions(
        row("D04", "Stockout", "Critical", target=100),
        donor("D02", excess=40.0),     # cheaper route first
        donor("D01", excess=100.0),
    )
    assert moves(out) == [("D02", "D04", 40), ("D01", "D04", 60)]


# ---------------------------------------------------------------------------
# T6, T7 and wording
# ---------------------------------------------------------------------------


def test_timing_labels():
    out = suggestions(
        row("D02", "Stockout Risk", target=60, stockout_date="2026-01-11"),   # lead 1: 01-11
        row("D03", "Stockout Risk", target=60, stockout_date="2026-01-12"),   # lead 3: 01-13
        row("D04", "Stockout", "Critical", target=60),
        donor("D01", excess=1000.0),
    )
    by_to = {s["to_depot_id"]: s for s in out}
    assert by_to["D02"]["arrival_date"] == "2026-01-11"
    assert by_to["D02"]["timing"] == config.TIMING_IN_TIME
    assert by_to["D03"]["arrival_date"] == "2026-01-13"
    assert by_to["D03"]["timing"] == config.TIMING_AFTER_STOCKOUT
    assert "after the projected stockout date 2026-01-12" in by_to["D03"]["reason"]
    assert by_to["D04"]["timing"] == config.TIMING_ALREADY_OUT


def test_planned_receipt_in_horizon_is_mentioned_and_not_counted():
    planned = [
        {"po_id": "PO_IN", "expected_arrival_date": "2026-01-12", "quantity": 40},
        {"po_id": "PO_OUT", "expected_arrival_date": "2026-01-20", "quantity": 40},
    ]
    out = suggestions(row("D02", "Stockout", "Critical", target=50, horizon=3, planned=planned),
                      donor("D01", excess=100.0))
    assert moves(out) == [("D01", "D02", 50)]          # the 40 planned units are not subtracted
    reason = out[0]["reason"]
    assert ("Planned receipt PO_IN (40 units, expected 2026-01-12) is not guaranteed "
            "and is not counted.") in reason
    assert "PO_OUT" not in reason                      # outside the 3-day horizon


def test_overdue_orders_are_described_and_not_counted():
    overdue = [
        {"po_id": "P1", "overdue_label": config.OVERDUE_DUE_TODAY, "days_overdue": 0},
        {"po_id": "P2", "overdue_label": config.OVERDUE_LATE_SHORT, "days_overdue": 1},
        {"po_id": "P3", "overdue_label": config.OVERDUE_LATE_LONG, "days_overdue": 22},
    ]
    out = suggestions(row("D02", "Stockout", "Critical", target=50, overdue=overdue),
                      donor("D01", excess=100.0))
    assert ("Overdue order P1 (due today, not yet received), P2 (1 day late), "
            "P3 (22 days late) are not counted as stock.") in out[0]["reason"]


def test_reasons_never_use_forbidden_wording_and_say_initial_assumption():
    out = suggestions(row("D02", "Stockout", "Critical", target=50), donor("D01", excess=100.0))
    reason = out[0]["reason"].lower()
    assert "in transit" not in reason and "stuck" not in reason
    assert "initial assumption, for planner review" in reason


def test_capacity_is_not_used_and_input_is_not_changed():
    res = result(row("D02", "Stockout", "Critical", target=50), donor("D01", excess=100.0))
    before = copy.deepcopy(res)
    first = suggest_transfers(res, fake_data())
    assert res == before                               # analysis result untouched
    res["depots"] = [{"depot_id": "D02", "capacity_status": "complete",
                      "capacity_utilisation_pct": 99.9}]
    assert suggest_transfers(res, fake_data()) == first


# ---------------------------------------------------------------------------
# Real data: 30 November, worked out by hand
# ---------------------------------------------------------------------------
# Approved 30 Nov figures (Phase 4 reason texts):
#   D02 S017 Overstock excess 133.57; D03 S017 Stockout Critical, closing 0,
#   ADD 19.36 -> target ~580.7.
#   D05 S013 Overstock excess 542.14; D06 S013 Risk, closing 43, ADD 9.36,
#   stockout 2026-12-05; D04 S013 Risk, closing 52, ADD 12.07, stockout 2026-12-05.
#   Routes: D02->D03 1 day 4.07; D05->D06 1 day 4.74; D05->D04 3 days 12.47.
#   Case size 24 for both SKUs.
# By hand:
#   1. D03 (Critical) first: min(133.57, ~580.7) = 133.57 -> 5 cases = 120.
#      Cost 120 x 4.07 = 488.40. Arrives 2026-12-01; D03 already in stockout.
#   2. D06 and D04 are both Risk on 2026-12-05; D06's route is faster (1 vs 3 days):
#      need ~280.8 - 43 = ~237.8 -> 9 cases = 216. Cost 216 x 4.74 = 1023.84.
#      Arrives 2026-12-01 <= 2026-12-05.
#   3. D04: donor left 542.14 - 216 = 326.14; need ~362.1 - 52 = ~310.1
#      -> 12 cases = 288. Cost 288 x 12.47 = 3591.36. Arrives 2026-12-03 <= 2026-12-05.
#   Donor D05 keeps 326.14 - 288 = 38.14 above target.


@pytest.fixture(scope="module")
def nov30(clean_data):
    return suggest_transfers(analyze_date(clean_data, "2026-11-30"), clean_data)


def test_30_november_by_hand(nov30):
    got = [
        (s["rank"], s["sku_id"], s["from_depot_id"], s["to_depot_id"], s["cases"],
         s["quantity_units"], s["arrival_date"], s["timing"], round(s["total_cost_inr"], 2))
        for s in nov30["suggestions"]
    ]
    assert got == [
        (1, "S017", "D02", "D03", 5, 120, "2026-12-01", config.TIMING_ALREADY_OUT, 488.40),
        (2, "S013", "D05", "D06", 9, 216, "2026-12-01", config.TIMING_IN_TIME, 1023.84),
        (3, "S013", "D05", "D04", 12, 288, "2026-12-03", config.TIMING_IN_TIME, 3591.36),
    ]
    excess = [(round(s["donor_excess_before"], 2), round(s["donor_excess_after"], 2))
              for s in nov30["suggestions"]]
    assert excess == [(133.57, 13.57), (542.14, 326.14), (326.14, 38.14)]
    assert nov30["receivers_total"] == 11
    assert nov30["receivers_with_same_sku_donor"] == 3
    assert nov30["note"] == config.TRANSFER_ASSUMPTIONS_NOTE


def test_30_november_reasons(nov30):
    d03, d06, d04 = (s["reason"] for s in nov30["suggestions"])
    assert d03.startswith(
        "Suggested transfer (initial assumption, for planner review): move 120 units "
        "(5 cases of 24) of S017 Milk Powder 500g from D02 Pune to D03 Nashik."
    )
    assert ("Planned receipt PO000834 (96 units, expected 2026-12-01) is not guaranteed "
            "and is not counted.") in d03
    assert "Overdue order PO001649 (due today, not yet received) is not counted as stock." in d06
    assert "Overdue order PO001061 (1 day late) is not counted as stock." in d04
    assert "on or before the projected stockout date 2026-12-05" in d04


def test_suggestions_do_not_change_the_analysis(clean_data):
    before = analyze_date(clean_data, "2026-11-30")
    snapshot = copy.deepcopy(before)
    suggest_transfers(before, clean_data)
    assert before == snapshot
    assert analyze_date(clean_data, "2026-11-30") == snapshot


# ---------------------------------------------------------------------------
# No future data (same setup as the Phase 4 leakage tests)
# ---------------------------------------------------------------------------

LEAKAGE_DATES = ["2026-09-20", "2026-09-21", "2026-09-22", "2026-09-23", "2026-11-30"]


def _orders_as_known_on(orders: pd.DataFrame, day: str) -> pd.DataFrame:
    d = pd.Timestamp(day)
    known = orders[orders["order_date"] <= d].copy()
    known.loc[known["actual_arrival_date"] > d, "actual_arrival_date"] = pd.NaT
    return known


@pytest.mark.parametrize("day", LEAKAGE_DATES)
def test_truncated_data_gives_same_transfers(clean_data, day):
    full = suggest_transfers(analysis.analyze_date(clean_data, day), clean_data)
    cut = clean_data.inventory[clean_data.inventory["date"] <= pd.Timestamp(day)]
    data = replace(clean_data, inventory=cut,
                   purchase_orders=_orders_as_known_on(clean_data.purchase_orders, day))
    assert suggest_transfers(analysis.analyze_date(data, day), data) == full
