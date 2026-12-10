"""Phase 2: demand window, ADD, unmet demand, cover, target, excess, shelf life."""

from __future__ import annotations

from datetime import date, timedelta

import pandas as pd
import pytest

from app import config, demand
from tests.conftest import clean_fixture, row

D = date(2026, 7, 30)  # analysis date used by the synthetic fixtures
PAIR = ("D01", "S001")


def _days_back(n: int) -> str:
    return (D - timedelta(days=n)).isoformat()


def _demand_rows(days_back: list[int], demanded: int = 10) -> list[dict]:
    """One D01/S001 row per day, n days before D (0 = D itself)."""
    return [row(_days_back(n), "D01", "S001", 100, 0, demanded, demanded, 100 - demanded)
            for n in days_back]


def _window(rows: list[dict], analysis_date=D) -> pd.Series:
    inv = clean_fixture(rows)
    return demand.demand_window(inv, analysis_date, ["D01"], ["S001"]).loc[PAIR]


def _series(values, dtype="Int64") -> pd.Series:
    return pd.Series(pd.array(values, dtype=dtype))


# ---------------------------------------------------------------------------
# Window selection (synthetic)
# ---------------------------------------------------------------------------


def test_primary_window_used_with_exactly_10_observations():
    w = _window(_demand_rows(list(range(10))))
    assert w["demand_window_days"] == 14
    assert w["demand_observation_count"] == 10
    assert w["average_daily_demand"] == 10


def test_fallback_used_when_primary_has_9_and_30_day_has_22():
    rows = _demand_rows(list(range(9)), demanded=10)          # 9 in primary
    rows += _demand_rows(list(range(16, 29)), demanded=20)    # 13 more in days 16-28 back
    w = _window(rows)
    assert w["demand_window_days"] == 30
    assert w["demand_observation_count"] == 22
    assert w["average_daily_demand"] == pytest.approx((9 * 10 + 13 * 20) / 22)


def test_fallback_used_with_exactly_20_observations():
    rows = _demand_rows(list(range(9))) + _demand_rows(list(range(14, 25)))  # 9 + 11
    w = _window(rows)
    assert w["demand_window_days"] == 30
    assert w["demand_observation_count"] == 20


def test_add_null_when_fallback_has_19_and_count_shows_30_day_value():
    rows = _demand_rows(list(range(9))) + _demand_rows(list(range(14, 24)))  # 9 + 10
    w = _window(rows)
    assert pd.isna(w["average_daily_demand"])
    assert pd.isna(w["demand_window_days"])
    assert w["demand_observation_count"] == 19  # 30-day count, last tried


def test_primary_preferred_even_when_30_day_window_is_fuller():
    rows = _demand_rows(list(range(10)), demanded=10) + _demand_rows(list(range(14, 30)), demanded=99)
    w = _window(rows)
    assert w["demand_window_days"] == 14
    assert w["average_daily_demand"] == 10


def test_rows_outside_window_and_after_d_are_ignored():
    rows = _demand_rows(list(range(12)))
    rows += _demand_rows([30, 45], demanded=999)          # before the 30-day window
    rows.append(row((D + timedelta(days=1)).isoformat(), "D01", "S001", 0, 0, 999, 0, 0))  # after D
    w = _window(rows)
    assert w["demand_observation_count"] == 12
    assert w["average_daily_demand"] == 10


def test_missing_days_are_not_counted_as_zero():
    rows = _demand_rows([0, 1, 2, 4, 5, 7, 8, 9, 11, 13], demanded=10)  # 10 of 14 days present
    w = _window(rows)
    assert w["demand_observation_count"] == 10
    assert w["average_daily_demand"] == 10  # not 100 / 14


def test_recorded_zero_demand_is_counted():
    rows = _demand_rows(list(range(5)), demanded=0) + _demand_rows(list(range(5, 10)), demanded=10)
    w = _window(rows)
    assert w["demand_observation_count"] == 10
    assert w["average_daily_demand"] == 5


def test_blank_demand_is_not_a_valid_observation():
    rows = _demand_rows(list(range(10)))
    rows[0]["units_demanded"] = None
    rows[0]["closing_stock"] = 100
    w = _window(rows)
    assert w["demand_observation_count"] == 9
    assert pd.isna(w["average_daily_demand"])  # 9 < 10 and 9 < 20


def test_selected_day_demand_is_included():
    rows = _demand_rows(list(range(1, 11)), demanded=10) + _demand_rows([0], demanded=120)
    w = _window(rows)
    assert w["demand_observation_count"] == 11
    assert w["average_daily_demand"] == pytest.approx(220 / 11)


def test_conflicting_rows_are_not_valid_observations():
    rows = _demand_rows(list(range(10)))
    rows.append(row(_days_back(3), "D01", "S001", 100, 0, 50, 50, 50))  # conflicts with day 3
    w = _window(rows)
    assert w["demand_observation_count"] == 9  # day 3 dropped, not summed or picked
    assert pd.isna(w["average_daily_demand"])


def test_every_pair_is_returned_even_without_rows():
    inv = clean_fixture(_demand_rows(list(range(10))))
    w = demand.demand_window(inv, D, ["D01", "D02"], ["S001"])
    assert len(w) == 2
    assert w.loc[("D02", "S001"), "demand_observation_count"] == 0
    assert pd.isna(w.loc[("D02", "S001"), "average_daily_demand"])


# ---------------------------------------------------------------------------
# Window selection on the real data
# ---------------------------------------------------------------------------


def _real_window(clean_data, day: str) -> pd.DataFrame:
    return demand.demand_window(clean_data.inventory, day, clean_data.depot_ids, clean_data.sku_ids)


def test_1_june_has_insufficient_history(clean_data):
    w = _real_window(clean_data, "2026-06-01")
    assert w["average_daily_demand"].isna().all()
    assert w["demand_window_days"].isna().all()
    assert (w["demand_observation_count"] == 1).all()


def test_9_june_has_9_observations_and_null_add(clean_data):
    w = _real_window(clean_data, "2026-06-09")
    assert w["average_daily_demand"].isna().all()
    assert (w["demand_observation_count"] == 9).all()


def test_10_june_is_first_date_with_primary_window(clean_data):
    w = _real_window(clean_data, "2026-06-10")
    assert (w["demand_window_days"] == 14).all()
    assert (w["demand_observation_count"] == 10).all()
    assert w["average_daily_demand"].notna().all()


@pytest.mark.parametrize(
    "day, expected_d07",
    [("2026-09-23", 12), ("2026-10-01", 12), ("2026-10-04", 12),
     ("2026-10-05", 13), ("2026-10-06", 14)],
)
def test_d07_gap_observation_counts(clean_data, day, expected_d07):
    w = _real_window(clean_data, day)
    d07 = w.xs("D07", level="depot_id")
    others = w.drop(index="D07", level="depot_id")
    assert (d07["demand_observation_count"] == expected_d07).all()
    assert (d07["demand_window_days"] == 14).all()
    assert (others["demand_observation_count"] == 14).all()


# ---------------------------------------------------------------------------
# Unmet demand
# ---------------------------------------------------------------------------


def test_unmet_demand_and_rate():
    demanded = _series([120, 50, 0, None, 30])
    sold = _series([100, 50, 0, 10, None])
    unmet = demand.unmet_demand(demanded, sold)
    rate = demand.unmet_demand_rate_pct(unmet, demanded)

    assert unmet.iloc[0] == 20
    assert unmet.iloc[1] == 0
    assert unmet.iloc[2] == 0
    assert pd.isna(unmet.iloc[3]) and pd.isna(unmet.iloc[4])

    assert rate.iloc[0] == pytest.approx(20 / 120 * 100)
    assert rate.iloc[1] == 0
    assert pd.isna(rate.iloc[2])  # demand 0: no division
    assert pd.isna(rate.iloc[3]) and pd.isna(rate.iloc[4])


def test_unmet_demand_never_negative():
    assert demand.unmet_demand(_series([5]), _series([8])).iloc[0] == 0


# ---------------------------------------------------------------------------
# Days of cover, target, excess
# ---------------------------------------------------------------------------


def test_cover_target_excess_normal_case():
    closing, add = _series([900]), _series([20.0], "Float64")
    target = demand.target_stock(closing, add)
    assert demand.days_of_cover(closing, add).iloc[0] == 45
    assert target.iloc[0] == 600
    assert demand.excess_stock(closing, target).iloc[0] == 300


def test_excess_is_never_negative():
    closing, add = _series([100]), _series([20.0], "Float64")
    target = demand.target_stock(closing, add)
    assert demand.excess_stock(closing, target).iloc[0] == 0


@pytest.mark.parametrize(
    "closing, add",
    [(500, 0.0), (500, None), (None, 20.0)],
    ids=["add_zero", "add_null", "closing_null"],
)
def test_cover_target_excess_null_when_inputs_unusable(closing, add):
    c, a = _series([closing]), _series([add], "Float64")
    target = demand.target_stock(c, a)
    assert pd.isna(demand.days_of_cover(c, a).iloc[0])
    assert pd.isna(target.iloc[0])
    assert pd.isna(demand.excess_stock(c, target).iloc[0])


@pytest.mark.parametrize("closing, expected", [(600, 30), (900, 45), (1200, 60), (1220, 61)])
def test_cover_is_exact_at_boundaries(closing, expected):
    cover = demand.days_of_cover(_series([closing]), _series([20.0], "Float64"))
    assert cover.iloc[0] == expected  # unrounded, exactly on the boundary


def test_zero_or_negative_closing_gives_zero_or_negative_cover():
    cover = demand.days_of_cover(_series([0, -10]), _series([10.0, 10.0], "Float64"))
    assert cover.tolist() == [0, -1]


# ---------------------------------------------------------------------------
# Shelf life
# ---------------------------------------------------------------------------


def test_shelf_life_ratio_and_exposure():
    cover = _series([120.0, 121.0, 60.0, None], "Float64")
    shelf = _series([120, 120, 120, 120])
    pct = demand.cover_to_shelf_life_pct(cover, shelf)
    exposure = demand.potential_shelf_life_exposure(pct)

    assert pct.iloc[0] == 100
    assert pct.iloc[2] == 50
    assert pd.isna(pct.iloc[3])
    assert exposure.tolist() == [False, True, False, False]  # equal to 100% does not trigger


# ---------------------------------------------------------------------------
# Day snapshot and combined metrics
# ---------------------------------------------------------------------------


def test_snapshot_missing_record_and_conflict():
    rows = [
        row(D.isoformat(), "D01", "S001", 100, 0, 10, 10, 90),
        row(D.isoformat(), "D01", "S002", 100, 0, 10, 10, 90),
        row(D.isoformat(), "D01", "S002", 100, 0, 12, 12, 88),  # conflict
        # D02/S001 has no row on D
    ]
    snap = demand.day_snapshot(clean_fixture(rows), D, ["D01", "D02"], ["S001", "S002"])

    assert snap.loc[("D01", "S001"), "closing_stock"] == 90
    assert snap.loc[("D01", "S001"), "closing_source"] == config.CLOSING_OBSERVED

    conflict = snap.loc[("D01", "S002")]
    assert conflict["has_conflict"]
    assert pd.isna(conflict["closing_stock"]) and pd.isna(conflict["units_demanded"])

    missing = snap.loc[("D02", "S001")]
    assert missing["closing_source"] == config.CLOSING_MISSING_RECORD
    assert pd.isna(missing["closing_stock"]) and pd.isna(missing["units_sold"])
    assert not missing["has_conflict"]


def test_d05_s006_on_15_september_uses_reconstructed_closing(clean_data):
    m = demand.demand_metrics_for_date(
        clean_data.inventory, clean_data.skus, "2026-09-15",
        clean_data.depot_ids, clean_data.sku_ids,
    )
    r = m.loc[("D05", "S006")]
    assert r["closing_stock"] == 295
    assert r["closing_source"] == config.CLOSING_RECONSTRUCTED
    assert r["units_demanded"] == 19 and r["units_sold"] == 19
    assert r["unmet_demand"] == 0

    # Independent check of ADD from the cleaned rows for 2-15 September.
    inv = clean_data.inventory
    window = inv[
        (inv["depot_id"] == "D05") & (inv["sku_id"] == "S006")
        & (inv["date"] >= pd.Timestamp("2026-09-02")) & (inv["date"] <= pd.Timestamp("2026-09-15"))
    ]
    assert len(window) == 14
    expected_add = window["units_demanded"].sum() / 14
    assert r["average_daily_demand"] == pytest.approx(expected_add)
    assert r["days_of_cover"] == pytest.approx(295 / expected_add)


def test_d07_on_21_september_is_missing_record(clean_data):
    m = demand.demand_metrics_for_date(
        clean_data.inventory, clean_data.skus, "2026-09-21",
        clean_data.depot_ids, clean_data.sku_ids,
    )
    d07 = m.xs("D07", level="depot_id")
    assert (d07["closing_source"] == config.CLOSING_MISSING_RECORD).all()
    assert d07["closing_stock"].isna().all()
    assert d07["unmet_demand"].isna().all()
    assert d07["days_of_cover"].isna().all()


def test_30_november_metrics(clean_data):
    m = demand.demand_metrics_for_date(
        clean_data.inventory, clean_data.skus, "2026-11-30",
        clean_data.depot_ids, clean_data.sku_ids,
    )
    assert len(m) == 160
    assert (m["closing_source"] == config.CLOSING_OBSERVED).all()
    assert (m["demand_window_days"] == 14).all()
    assert (m["demand_observation_count"] == 14).all()
    assert m["average_daily_demand"].notna().all()
    # Closing stock comes straight from the cleaned inventory, unchanged.
    inv = clean_data.inventory
    nov30 = inv[inv["date"] == pd.Timestamp("2026-11-30")].set_index(["depot_id", "sku_id"])
    assert (m["closing_stock"] == nov30["analysis_closing_stock"].reindex(m.index)).all()
