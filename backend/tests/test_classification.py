"""Phase 3: status, severity and precedence (approved decisions D1-D12)."""

from __future__ import annotations

import pandas as pd
import pytest

from app import classification as cl
from app import config, demand, projection
from tests.conftest import clean_fixture, row

D = pd.Timestamp("2026-07-15")

STOCKOUT = config.STATUS_STOCKOUT
RISK = config.STATUS_RISK
OVERSTOCK = config.STATUS_OVERSTOCK
HEALTHY = config.STATUS_HEALTHY
NA = config.STATUS_NOT_ASSESSABLE


def day(n: int) -> pd.Timestamp:
    return D + pd.Timedelta(days=n)


def run(closing, unmet, add, horizon=5, receipts=None, has_conflict=False):
    """Project and classify one pair, reusing the real formula functions."""
    closing_s = pd.Series(pd.array([closing], dtype="Int64"))
    add_s = pd.Series(pd.array([add], dtype="Float64"))
    cover = demand.days_of_cover(closing_s, add_s).iloc[0]
    days, first = projection.project_stock(closing, add, D, horizon, receipts or {})
    status, severity, stockout_date = cl.classify_pair(
        closing, unmet, add, cover, has_conflict, first
    )
    return {"status": status, "severity": severity, "date": stockout_date,
            "days": days, "cover": cover}


# ---------------------------------------------------------------------------
# Stockout state and severity
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "closing, unmet, expected",
    [
        (0, 0, True), (-5, 0, True), (0, 10, True), (120, 15, True),
        (None, 15, True), (0, None, True),
        (100, 0, False),
        (None, 0, None), (100, None, None), (None, None, None),
    ],
)
def test_stockout_state(closing, unmet, expected):
    closing = pd.NA if closing is None else closing
    unmet = pd.NA if unmet is None else unmet
    assert cl.stockout_state(closing, unmet) is expected


@pytest.mark.parametrize(
    "closing, unmet, severity",
    [
        (0, 0, "High"),          # closing <= 0, unmet 0
        (0, 10, "Critical"),     # closing <= 0, unmet > 0 (both: Critical)
        (120, 15, "Critical"),   # positive stock does not cancel unmet demand
        (None, 15, "Critical"),  # unmet demand establishes Stockout with closing unknown
        (0, None, "High"),       # unmet demand not confirmed
    ],
)
def test_stockout_cases(closing, unmet, severity):
    closing = pd.NA if closing is None else closing
    unmet = pd.NA if unmet is None else unmet
    r = run(closing, unmet, 20.0)
    assert (r["status"], r["severity"], r["date"]) == (STOCKOUT, severity, None)


def test_reconstructed_closing_at_or_below_zero_is_stockout():
    inv = clean_fixture([row("2026-07-15", "D01", "S001", 5, 0, 5, 5, None)])
    snap = demand.day_snapshot(inv, D, ["D01"], ["S001"]).loc[("D01", "S001")]
    assert snap["closing_source"] == config.CLOSING_RECONSTRUCTED
    assert snap["closing_stock"] == 0
    assert cl.stockout_state(snap["closing_stock"], 0) is True


# ---------------------------------------------------------------------------
# Not Assessable cases (D5, D6, D7, D9)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "closing, unmet",
    [(None, 0), (100, None), (None, None)],
    ids=["closing_unknown_unmet_0", "closing_positive_unmet_unknown", "both_unknown"],
)
def test_unknown_stockout_is_not_assessable_and_risk_not_checked(closing, unmet):
    closing = pd.NA if closing is None else closing
    unmet = pd.NA if unmet is None else unmet
    # For positive known closing with unknown unmet demand, the projection
    # would trigger, but the unknown stockout state prevents Stockout Risk.
    r = run(closing, unmet, 200.0, horizon=5)
    assert (r["status"], r["severity"], r["date"]) == (NA, None, None)


def test_stockout_unknown_with_known_inputs_still_gets_projection():
    r = run(100, pd.NA, 50.0, horizon=3)
    assert r["status"] == NA
    assert len(r["days"]) == 3     # projection shown (D11)
    assert r["date"] is None       # risk not checked (D5)


def test_no_stockout_and_unknown_add_is_not_assessable():
    r = run(100, 0, pd.NA)
    assert (r["status"], r["severity"], r["date"], r["days"]) == (NA, None, None, [])


def test_zero_add_with_positive_stock_is_not_assessable():
    r = run(100, 0, 0.0, horizon=4)
    assert (r["status"], r["severity"], r["date"]) == (NA, None, None)
    assert pd.isna(r["cover"])
    assert [d["projected_eod_stock"] for d in r["days"]] == [100.0] * 4


def test_conflict_is_not_assessable_even_with_stockout_signal():
    r = run(0, 10, 20.0, has_conflict=True)
    assert (r["status"], r["severity"], r["date"]) == (NA, None, None)


# ---------------------------------------------------------------------------
# Overstock severity boundaries (approved boundary test 1)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "closing, cover, status, severity",
    [
        (600, 30.0, HEALTHY, None),       # exactly 30 is not Overstock
        (601, 30.05, OVERSTOCK, "Low"),   # just above 30
        (900, 45.0, OVERSTOCK, "Low"),
        (910, 45.5, OVERSTOCK, "Medium"),
        (1200, 60.0, OVERSTOCK, "Medium"),
        (1220, 61.0, OVERSTOCK, "High"),
    ],
)
def test_overstock_boundaries(closing, cover, status, severity):
    r = run(closing, 0, 20.0, horizon=6)
    assert r["cover"] == pytest.approx(cover)
    assert (r["status"], r["severity"], r["date"]) == (status, severity, None)


def test_cover_exactly_30_projection_stays_positive():
    r = run(600, 0, 20.0, horizon=6)
    assert r["days"][-1]["stock_before_receipt"] == 480


# ---------------------------------------------------------------------------
# Approved boundary tests 2-5
# ---------------------------------------------------------------------------


def test_overstock_with_six_day_horizon():
    r = run(620, 0, 20.0, horizon=6)  # cover 31, e.g. D07 (lead time 4)
    assert len(r["days"]) == 6
    assert all(d["stock_before_receipt"] > 0 for d in r["days"])
    assert r["days"][-1]["stock_before_receipt"] == 500
    assert (r["status"], r["severity"], r["date"]) == (OVERSTOCK, "Low", None)


def test_positive_stock_with_unmet_demand_and_high_cover_is_stockout():
    closing, add = 800, 20.0
    unmet = demand.unmet_demand(pd.Series(pd.array([30], dtype="Int64")),
                                pd.Series(pd.array([20], dtype="Int64"))).iloc[0]
    r = run(closing, unmet, add)
    assert unmet == 10 and r["cover"] == 40  # would be Overstock Low on its own
    assert (r["status"], r["severity"], r["date"]) == (STOCKOUT, "Critical", None)

    # Overstock numbers stay available beside the higher-priority status.
    c = pd.Series(pd.array([closing], dtype="Int64"))
    target = demand.target_stock(c, pd.Series(pd.array([add], dtype="Float64")))
    assert target.iloc[0] == 600
    assert demand.excess_stock(c, target).iloc[0] == 200


def test_existing_stockout_keeps_negative_projection_and_null_date():
    r = run(0, 10, 20.0, horizon=5)
    assert [d["stock_before_receipt"] for d in r["days"]] == [-20.0, -40.0, -60.0, -80.0, -100.0]
    assert (r["status"], r["severity"]) == (STOCKOUT, "Critical")
    assert r["date"] is None  # not "first becomes a stockout on D+1"


def test_existing_stockout_without_unmet_demand_keeps_null_date():
    r = run(0, 0, 20.0, horizon=5)
    assert (r["status"], r["severity"], r["date"]) == (STOCKOUT, "High", None)
    assert r["days"][0]["stock_before_receipt"] == -20


def test_risk_on_receipt_day_is_checked_before_the_receipt():
    r = run(50, 0, 30.0, horizon=4, receipts={day(2): 100})
    assert r["days"][1]["stock_before_receipt"] == -10
    assert r["days"][1]["projected_eod_stock"] == 90
    assert (r["status"], r["severity"], r["date"]) == (RISK, None, day(2))


def test_risk_when_stock_is_exactly_zero_on_receipt_day():
    r = run(60, 0, 30.0, horizon=4, receipts={day(2): 100})
    assert r["days"][1]["stock_before_receipt"] == 0
    assert (r["status"], r["date"]) == (RISK, day(2))


def test_no_risk_when_receipt_arrives_before_the_dip():
    r = run(50, 0, 30.0, horizon=4, receipts={day(1): 100})
    assert [d["stock_before_receipt"] for d in r["days"]] == [20.0, 90.0, 60.0, 30.0]
    assert (r["status"], r["severity"], r["date"]) == (HEALTHY, None, None)


# ---------------------------------------------------------------------------
# Precedence
# ---------------------------------------------------------------------------


def test_stockout_beats_stockout_risk():
    r = run(0, 5, 30.0, horizon=4)
    assert r["status"] == STOCKOUT


def test_stockout_risk_beats_overstock_inputs():
    # classify_pair checks the trigger before cover; cover 40 here is only possible
    # with an externally supplied trigger, which proves the order of checks.
    status, severity, date = cl.classify_pair(800, 0, 20.0, 40.0, False, day(3))
    assert (status, severity, date) == (RISK, None, day(3))


def test_status_counts_lists_all_five_statuses():
    df = pd.DataFrame({"main_status": [STOCKOUT, HEALTHY, HEALTHY]})
    assert cl.status_counts(df) == {STOCKOUT: 1, RISK: 0, OVERSTOCK: 0, HEALTHY: 2, NA: 0}


# ---------------------------------------------------------------------------
# End to end through classify_date with synthetic files
# ---------------------------------------------------------------------------


def _orders(rows):
    df = pd.DataFrame(rows, columns=["po_id", "depot_id", "sku_id", "order_date",
                                     "expected_arrival_date", "actual_arrival_date", "quantity"])
    for col in ["order_date", "expected_arrival_date", "actual_arrival_date"]:
        df[col] = pd.to_datetime(df[col], format="%Y-%m-%d")
    df["quantity"] = df["quantity"].astype("Int64")
    return df


def test_classify_date_uses_only_planned_receipts_on_expected_date():
    # D02 (lead time 2 -> horizon 4). 14 days of demand 30, closing 50 on D.
    rows = [row((D - pd.Timedelta(days=n)).strftime("%Y-%m-%d"), "D02", "S001", 80, 0, 30, 30, 50)
            for n in range(14)]
    inventory = clean_fixture(rows)
    depots = pd.DataFrame({"depot_id": ["D02"],
                           "replenishment_lead_time_days": pd.array([2], dtype="Int64")})
    skus = pd.DataFrame({"sku_id": ["S001"], "shelf_life_days": pd.array([180], dtype="Int64")})
    orders = _orders([
        ("PLANNED", "D02", "S001", "2026-07-14", "2026-07-17", None, 100),          # D+2
        ("ARRIVED", "D02", "S001", "2026-07-12", "2026-07-15", "2026-07-15", 999),  # already in stock
        ("OVERDUE", "D02", "S001", "2026-07-10", "2026-07-13", None, 999),          # excluded
        ("FUTURE", "D02", "S001", "2026-07-16", "2026-07-17", None, 999),           # not known on D
    ])

    r = cl.classify_date(inventory, orders, depots, skus, D, ["D02"], ["S001"]).loc[("D02", "S001")]

    assert r["risk_horizon_days"] == 4
    assert [d["planned_receipts"] for d in r["projection"]] == [0, 100, 0, 0]
    assert [d["stock_before_receipt"] for d in r["projection"]] == [20.0, -10.0, 60.0, 30.0]
    assert r["main_status"] == RISK
    assert pd.isna(r["severity"])
    assert r["projected_stockout_date"] == day(2)
    assert r["closing_stock"] == 50  # arrived quantity not added again


# ---------------------------------------------------------------------------
# Real data
# ---------------------------------------------------------------------------


@pytest.fixture(scope="session")
def all_dates(clean_data):
    """classify_date for every date in the range, computed once."""
    return {
        d.strftime("%Y-%m-%d"): cl.classify_date(
            clean_data.inventory, clean_data.purchase_orders, clean_data.depots,
            clean_data.skus, d, clean_data.depot_ids, clean_data.sku_ids,
        )
        for d in pd.date_range(clean_data.analysis_start, clean_data.analysis_end)
    }


def test_every_date_has_160_rows_and_counts_sum_to_160(all_dates):
    assert len(all_dates) == 183
    for result in all_dates.values():
        assert len(result) == 160
        assert sum(cl.status_counts(result).values()) == 160


def test_projected_stockout_date_only_on_stockout_risk_rows(all_dates):
    for result in all_dates.values():
        is_risk = result["main_status"] == RISK
        assert (is_risk == result["projected_stockout_date"].notna()).all()


def test_severity_matches_status_on_every_row(all_dates):
    allowed = {
        STOCKOUT: {"Critical", "High"},
        OVERSTOCK: {"Low", "Medium", "High"},
    }
    for result in all_dates.values():
        for status, severity in zip(result["main_status"], result["severity"]):
            if status in allowed:
                assert severity in allowed[status]
            else:
                assert pd.isna(severity)


def test_not_assessable_only_on_1_to_9_june_and_d07_gap(all_dates):
    total = 0
    for date_text, result in all_dates.items():
        na = result[result["main_status"] == NA]
        total += len(na)
        if date_text <= "2026-06-09":
            assert len(na) == 160
        elif date_text in ("2026-09-21", "2026-09-22"):
            assert len(na) == 20
            assert set(na.index.get_level_values("depot_id")) == {"D07"}
            assert (na["closing_source"] == config.CLOSING_MISSING_RECORD).all()
        else:
            assert len(na) == 0
    assert total == 1440 + 40


def test_first_full_classification_on_10_june(all_dates):
    result = all_dates["2026-06-10"]
    assert (result["main_status"] != NA).all()
    assert result["projection"].map(len).gt(0).all()


def test_total_stockouts_match_rule_count(all_dates):
    assert sum(cl.status_counts(r)[STOCKOUT] for r in all_dates.values()) == 66


def test_d05_s006_on_15_september(all_dates):
    r = all_dates["2026-09-15"].loc[("D05", "S006")]
    assert r["closing_stock"] == 295
    assert r["closing_source"] == config.CLOSING_RECONSTRUCTED
    assert r["risk_horizon_days"] == 5
    assert r["main_status"] == HEALTHY
    assert r["projection"][-1]["stock_before_receipt"] > 0


def test_d07_on_23_september_is_classified_with_12_observations(all_dates):
    d07 = all_dates["2026-09-23"].xs("D07", level="depot_id")
    assert (d07["demand_observation_count"] == 12).all()
    assert (d07["main_status"] != NA).all()


def test_projection_length_matches_depot_horizon_on_30_november(all_dates, clean_data):
    result = all_dates["2026-11-30"]
    lead = clean_data.depots.set_index("depot_id")["replenishment_lead_time_days"]
    for (depot_id, _), r in result.iterrows():
        assert r["risk_horizon_days"] == lead[depot_id] + 2
        assert len(r["projection"]) == r["risk_horizon_days"]


def test_30_november_stockouts(all_dates):
    result = all_dates["2026-11-30"]
    stockouts = result[result["main_status"] == STOCKOUT]
    assert sorted(stockouts.index) == [("D01", "S004"), ("D01", "S009"),
                                       ("D02", "S020"), ("D03", "S017")]
    assert (stockouts["severity"] == "Critical").all()
    assert stockouts["projected_stockout_date"].isna().all()
    assert sum(cl.status_counts(result).values()) == 160
