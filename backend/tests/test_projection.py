"""Phase 3: daily projected stock (approved decisions D1-D4)."""

from __future__ import annotations

import pandas as pd
import pytest

from app import projection

D = pd.Timestamp("2026-07-15")


def day(n: int) -> pd.Timestamp:
    return D + pd.Timedelta(days=n)


def before(days: list[dict]) -> list[float]:
    return [d["stock_before_receipt"] for d in days]


def eod(days: list[dict]) -> list[float]:
    return [d["projected_eod_stock"] for d in days]


# ---------------------------------------------------------------------------
# Horizon (D3)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("lead_time, horizon", [(2, 4), (3, 5), (4, 6)])
def test_risk_horizon_is_lead_time_plus_two(lead_time, horizon):
    assert projection.risk_horizon_days(lead_time) == horizon


def test_projection_covers_d_plus_1_to_d_plus_horizon():
    days, _ = projection.project_stock(100, 10.0, D, 5, {})
    assert [d["date"] for d in days] == [day(n) for n in range(1, 6)]  # D itself not re-projected


# ---------------------------------------------------------------------------
# Flat demand (D1) and formulas
# ---------------------------------------------------------------------------


def test_flat_add_is_subtracted_every_day():
    days, first = projection.project_stock(100, 30.0, D, 3, {})
    assert [d["forecast_demand"] for d in days] == [30.0, 30.0, 30.0]
    assert eod(days) == [70.0, 40.0, 10.0]
    assert first is None


def test_values_are_not_rounded():
    days, _ = projection.project_stock(100, 33.333333, D, 1, {})
    assert days[0]["projected_eod_stock"] == pytest.approx(66.666667)
    assert days[0]["projected_eod_stock"] != 67


# ---------------------------------------------------------------------------
# Receipts
# ---------------------------------------------------------------------------


def test_receipt_added_on_expected_date_not_earlier():
    days, _ = projection.project_stock(100, 30.0, D, 4, {day(3): 50})
    assert [d["planned_receipts"] for d in days] == [0, 0, 50, 0]
    assert eod(days) == [70.0, 40.0, 60.0, 30.0]


def test_receipt_on_last_horizon_day_counts_and_after_it_does_not():
    days, _ = projection.project_stock(100, 10.0, D, 4, {day(4): 7, day(5): 1000})
    assert [d["planned_receipts"] for d in days] == [0, 0, 0, 7]
    assert eod(days)[-1] == 67.0


# ---------------------------------------------------------------------------
# Trigger: stock BEFORE the receipt, <= 0 (D2)
# ---------------------------------------------------------------------------


def test_trigger_checked_before_receipt_on_receipt_day():
    days, first = projection.project_stock(50, 30.0, D, 4, {day(2): 100})
    assert before(days) == [20.0, -10.0, 60.0, 30.0]
    assert eod(days) == [20.0, 90.0, 60.0, 30.0]
    assert first == day(2)  # end-of-day stock never goes <= 0, but the pre-receipt dip does


def test_trigger_at_exactly_zero():
    _, first = projection.project_stock(60, 30.0, D, 4, {day(2): 100})
    assert first == day(2)


def test_no_trigger_when_stock_stays_just_above_zero():
    _, first = projection.project_stock(60.01, 30.0, D, 2, {})
    assert first is None


def test_first_trigger_day_is_the_earliest():
    _, first = projection.project_stock(25, 10.0, D, 5, {})
    assert first == day(3)  # 15, 5, -5, ...


# ---------------------------------------------------------------------------
# Negative values (D4), zero and unknown inputs
# ---------------------------------------------------------------------------


def test_negative_values_carry_forward_without_floor():
    days, _ = projection.project_stock(20, 30.0, D, 3, {day(2): 100})
    assert before(days) == [-10.0, -40.0, 30.0]
    assert eod(days) == [-10.0, 60.0, 30.0]


def test_zero_add_gives_flat_projection_and_no_trigger():
    days, first = projection.project_stock(50, 0.0, D, 4, {})
    assert eod(days) == [50.0] * 4
    assert first is None


@pytest.mark.parametrize("closing, add", [(None, 10.0), (100, None), (pd.NA, pd.NA)])
def test_no_projection_when_closing_or_add_unknown(closing, add):
    assert projection.project_stock(closing, add, D, 5, {day(1): 10}) == ([], None)
