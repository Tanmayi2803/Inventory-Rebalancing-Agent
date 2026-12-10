"""Phase 1: data cleaning rules from blueprint section C."""

from __future__ import annotations

from datetime import date, timedelta

import pandas as pd

from app import cleaning, config
from tests.conftest import make_inventory, row


def _one(df: pd.DataFrame, day: str, depot: str, sku: str) -> pd.Series:
    match = df[
        (df["date"] == pd.Timestamp(day)) & (df["depot_id"] == depot) & (df["sku_id"] == sku)
    ]
    assert len(match) == 1, f"expected one row for {day} {depot} {sku}, got {len(match)}"
    return match.iloc[0]


# ---------------------------------------------------------------------------
# Exact duplicates
# ---------------------------------------------------------------------------


def test_fifteen_exact_duplicates_removed(clean_data):
    assert len(clean_data.duplicate_rows_removed) == 15
    assert len(clean_data.inventory) == 29_255 - 15


def test_duplicate_on_30_november_is_d06_s003(clean_data):
    removed = clean_data.duplicate_rows_removed
    on_30_nov = removed[removed["date"] == pd.Timestamp("2026-11-30")]
    assert list(zip(on_30_nov["depot_id"], on_30_nov["sku_id"])) == [("D06", "S003")]


def test_exact_duplicate_fixture_keeps_one_copy():
    inv = make_inventory(
        [
            row("2026-06-01", "D01", "S001", 100, 0, 10, 10, 90),
            row("2026-06-01", "D01", "S001", 100, 0, 10, 10, 90),
            row("2026-06-01", "D01", "S002", 50, 0, 5, 5, None),
            row("2026-06-01", "D01", "S002", 50, 0, 5, 5, None),
        ]
    )
    kept, removed = cleaning.remove_exact_duplicates(inv)
    assert len(kept) == 2
    assert len(removed) == 2


# ---------------------------------------------------------------------------
# Conflicting rows
# ---------------------------------------------------------------------------


def test_real_data_has_no_conflicting_keys(clean_data):
    assert len(clean_data.conflicting_keys) == 0
    assert not clean_data.inventory["has_conflict"].any()


def test_conflicting_rows_are_flagged_not_summed_or_dropped():
    inv = make_inventory(
        [
            row("2026-06-01", "D01", "S001", 100, 0, 10, 10, 90),
            row("2026-06-01", "D01", "S001", 100, 0, 12, 12, 88),  # same key, different values
            row("2026-06-01", "D01", "S002", 50, 0, 5, 5, 45),
        ]
    )
    kept, removed = cleaning.remove_exact_duplicates(inv)
    assert len(removed) == 0

    flagged, conflicts = cleaning.flag_conflicting_keys(kept)
    assert len(flagged) == 3  # nothing summed or dropped
    assert flagged["has_conflict"].tolist() == [True, True, False]
    assert len(conflicts) == 1
    assert conflicts.iloc[0]["sku_id"] == "S001"
    assert conflicts.iloc[0]["row_count"] == 2
    # Original values are untouched.
    assert sorted(flagged[flagged["has_conflict"]]["closing_stock"].tolist()) == [88, 90]


# ---------------------------------------------------------------------------
# Closing stock reconstruction
# ---------------------------------------------------------------------------


def test_58_closings_reconstructed(clean_data):
    inv = clean_data.inventory
    reconstructed = inv[inv["closing_source"] == config.CLOSING_RECONSTRUCTED]
    assert len(reconstructed) == 58
    assert (inv["closing_source"] == config.CLOSING_UNAVAILABLE).sum() == 0
    # The original blank is preserved.
    assert reconstructed["closing_stock"].isna().all()
    # Reconstructed value = opening + received - sold.
    expected = (
        reconstructed["opening_stock"]
        + reconstructed["units_received"]
        - reconstructed["units_sold"]
    )
    assert (reconstructed["reconstructed_closing_stock"] == expected).all()
    assert (reconstructed["analysis_closing_stock"] == expected).all()


def test_reconstructions_match_next_day_opening(clean_data):
    inv = clean_data.inventory
    indexed = inv.set_index(["date", "depot_id", "sku_id"])
    reconstructed = inv[inv["closing_source"] == config.CLOSING_RECONSTRUCTED]
    checked = 0
    for _, r in reconstructed.iterrows():
        next_key = (r["date"] + timedelta(days=1), r["depot_id"], r["sku_id"])
        if next_key in indexed.index:
            assert indexed.loc[next_key, "opening_stock"] == r["reconstructed_closing_stock"]
            checked += 1
    assert checked == 58


def test_no_reconstruction_on_30_november(clean_data):
    inv = clean_data.inventory
    on_30_nov = inv[inv["date"] == pd.Timestamp("2026-11-30")]
    assert (on_30_nov["closing_source"] == config.CLOSING_OBSERVED).all()
    assert on_30_nov["closing_stock"].notna().all()


def test_d05_s006_on_15_september_reconstructs_to_295(clean_data):
    r = _one(clean_data.inventory, "2026-09-15", "D05", "S006")
    assert pd.isna(r["closing_stock"])  # original blank kept
    assert r["closing_source"] == config.CLOSING_RECONSTRUCTED
    assert r["reconstructed_closing_stock"] == 295
    assert r["analysis_closing_stock"] == 295
    assert (r["opening_stock"], r["units_received"], r["units_sold"]) == (314, 0, 19)


def test_observed_closing_is_not_marked_reconstructed(clean_data):
    inv = clean_data.inventory
    observed = inv[inv["closing_source"] == config.CLOSING_OBSERVED]
    assert observed["reconstructed_closing_stock"].isna().all()
    assert (observed["analysis_closing_stock"] == observed["closing_stock"]).all()


def test_missing_movement_input_is_not_reconstructed():
    inv = make_inventory(
        [
            row("2026-06-01", "D01", "S001", 100, 0, 10, None, None),  # sold missing
            row("2026-06-01", "D01", "S002", None, 0, 5, 5, None),  # opening missing
            row("2026-06-01", "D01", "S003", 60, 0, 5, 5, None),  # reconstructable
        ]
    )
    out = cleaning.add_closing_stock_source(inv)
    assert out["closing_source"].tolist() == [
        config.CLOSING_UNAVAILABLE,
        config.CLOSING_UNAVAILABLE,
        config.CLOSING_RECONSTRUCTED,
    ]
    # Unavailable stays missing, never zero.
    assert out["analysis_closing_stock"].iloc[:2].isna().all()
    assert out["reconstructed_closing_stock"].iloc[:2].isna().all()
    assert out["analysis_closing_stock"].iloc[2] == 55


def test_reconstructed_value_can_be_zero_or_negative():
    # A reconstruction is not clipped; it is kept as calculated.
    inv = make_inventory([row("2026-06-01", "D01", "S001", 5, 0, 8, 5, None)])
    out = cleaning.add_closing_stock_source(inv)
    assert out["analysis_closing_stock"].iloc[0] == 0
    assert out["closing_source"].iloc[0] == config.CLOSING_RECONSTRUCTED


# ---------------------------------------------------------------------------
# Identity check
# ---------------------------------------------------------------------------


def test_real_data_has_no_identity_mismatch(clean_data):
    assert not clean_data.inventory["identity_mismatch"].any()


def test_identity_violation_is_flagged_and_not_overwritten():
    inv = make_inventory(
        [
            row("2026-06-01", "D01", "S001", 100, 0, 10, 10, 80),  # should be 90
            row("2026-06-01", "D01", "S002", 50, 0, 5, 5, 45),  # correct
            row("2026-06-01", "D01", "S003", 50, 0, 5, 5, None),  # blank: not checked
        ]
    )
    out = cleaning.check_movement_identity(cleaning.add_closing_stock_source(inv))
    assert out["identity_mismatch"].tolist() == [True, False, False]
    assert out["closing_stock"].iloc[0] == 80  # observed value kept
    assert out["analysis_closing_stock"].iloc[0] == 80


# ---------------------------------------------------------------------------
# Missing date-depot-SKU records
# ---------------------------------------------------------------------------


def test_missing_records_are_d07_on_21_and_22_september(clean_data):
    missing = clean_data.missing_records
    assert len(missing) == 40
    assert set(missing["depot_id"]) == {"D07"}
    assert set(missing["date"]) == {pd.Timestamp("2026-09-21"), pd.Timestamp("2026-09-22")}
    assert sorted(missing["sku_id"].unique()) == clean_data.sku_ids


def test_missing_records_are_not_filled(clean_data):
    inv = clean_data.inventory
    d07_gap = inv[
        (inv["depot_id"] == "D07")
        & inv["date"].isin([pd.Timestamp("2026-09-21"), pd.Timestamp("2026-09-22")])
    ]
    assert d07_gap.empty  # no zero rows were invented


def test_find_missing_records_fixture():
    inv = make_inventory([row("2026-06-01", "D01", "S001", 10, 0, 1, 1, 9)])
    missing = cleaning.find_missing_records(
        inv, ["D01", "D02"], ["S001"], date(2026, 6, 1), date(2026, 6, 2)
    )
    keys = list(zip(missing["date"].dt.date, missing["depot_id"], missing["sku_id"]))
    assert keys == [
        (date(2026, 6, 1), "D02", "S001"),
        (date(2026, 6, 2), "D01", "S001"),
        (date(2026, 6, 2), "D02", "S001"),
    ]


def test_recorded_zero_demand_is_kept():
    inv = make_inventory([row("2026-06-01", "D01", "S001", 10, 0, 0, 0, 10)])
    kept, _ = cleaning.remove_exact_duplicates(inv)
    out = cleaning.add_closing_stock_source(kept)
    assert out["units_demanded"].iloc[0] == 0
    assert out["units_demanded"].notna().all()


# ---------------------------------------------------------------------------
# 30 November checks and summary counts
# ---------------------------------------------------------------------------


def test_30_november_has_160_unique_keys(clean_data):
    inv = clean_data.inventory
    on_30_nov = inv[inv["date"] == pd.Timestamp("2026-11-30")]
    assert len(on_30_nov) == 160
    assert not on_30_nov.duplicated(["depot_id", "sku_id"]).any()


def test_quality_summary_counts(clean_data):
    assert clean_data.quality_summary() == {
        "raw_inventory_rows": 29_255,
        "clean_inventory_rows": 29_240,
        "exact_duplicate_rows_removed_total": 15,
        "conflicting_keys": 0,
        "observed_closing_rows": 29_240 - 58,
        "reconstructed_closing_rows": 58,
        "unavailable_closing_rows": 0,
        "identity_mismatch_rows": 0,
        "missing_inventory_records": 40,
    }
