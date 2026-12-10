"""Inventory data cleaning (blueprint section C).

All functions take a DataFrame and return a new one. Nothing is written
to disk. The rules:

1. Exact duplicates: drop identical copies, keep one, record what was removed.
2. Conflicting rows: rows that share date, depot and SKU but differ are
   NOT summed and NOT dropped. They are kept and flagged (has_conflict).
   Later phases report that combination as Not Assessable.
3. Closing stock: a blank is unknown, not zero. If opening, received and
   sold are all present, estimate it as opening + received - sold, store
   it separately, keep the original blank, and mark it "reconstructed".
4. Identity check: where closing stock is present, warn if
   opening + received - sold does not equal it. Never overwrite it.
5. Missing date-depot-SKU rows are listed, never created or filled with zero.
"""

from __future__ import annotations

from datetime import date

import pandas as pd

from app import config

KEY_COLUMNS = ["date", "depot_id", "sku_id"]


def remove_exact_duplicates(inventory: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Drop rows that are identical in every column, keeping the first copy.

    Returns (deduplicated inventory, the extra copies that were removed).
    """
    is_extra_copy = inventory.duplicated(keep="first")
    removed = inventory[is_extra_copy].reset_index(drop=True)
    kept = inventory[~is_extra_copy].reset_index(drop=True)
    return kept, removed


def flag_conflicting_keys(inventory: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Flag date-depot-SKU keys that still have more than one (different) row.

    Run this after remove_exact_duplicates, so any remaining repeat of a
    key means the rows disagree. Rows are kept as they are.

    Returns (inventory with a 'has_conflict' column, one row per conflicting key
    with the number of rows it has).
    """
    df = inventory.copy()
    rows_per_key = df.groupby(KEY_COLUMNS)["depot_id"].transform("size")
    df["has_conflict"] = rows_per_key > 1

    conflicts = (
        df[df["has_conflict"]]
        .groupby(KEY_COLUMNS)
        .size()
        .reset_index(name="row_count")
    )
    return df, conflicts


def add_closing_stock_source(inventory: pd.DataFrame) -> pd.DataFrame:
    """Add the closing-stock columns used by the analysis.

    New columns:
      reconstructed_closing_stock  opening + received - sold, only on rows
                                   whose closing_stock is blank and whose
                                   three movement inputs are all present
      analysis_closing_stock       observed closing if present, else the
                                   reconstructed value, else <NA>
      closing_source               "observed", "reconstructed" or "unavailable"

    The original closing_stock column is left exactly as loaded.
    """
    df = inventory.copy()

    closing_present = df["closing_stock"].notna()
    inputs_present = (
        df["opening_stock"].notna()
        & df["units_received"].notna()
        & df["units_sold"].notna()
    )
    can_reconstruct = ~closing_present & inputs_present

    estimate = df["opening_stock"] + df["units_received"] - df["units_sold"]
    df["reconstructed_closing_stock"] = estimate.where(can_reconstruct).astype("Int64")

    df["analysis_closing_stock"] = (
        df["closing_stock"].fillna(df["reconstructed_closing_stock"]).astype("Int64")
    )

    df["closing_source"] = config.CLOSING_UNAVAILABLE
    df.loc[can_reconstruct, "closing_source"] = config.CLOSING_RECONSTRUCTED
    df.loc[closing_present, "closing_source"] = config.CLOSING_OBSERVED
    return df


def check_movement_identity(inventory: pd.DataFrame) -> pd.DataFrame:
    """Add 'identity_mismatch': True where an observed closing stock does not
    equal opening + received - sold.

    Only checked when all four values are present. The observed closing
    stock is never changed.
    """
    df = inventory.copy()
    expected = df["opening_stock"] + df["units_received"] - df["units_sold"]
    mismatch = (expected != df["closing_stock"]).fillna(False)
    df["identity_mismatch"] = mismatch.astype(bool)
    return df


def find_missing_records(
    inventory: pd.DataFrame,
    depot_ids: list[str],
    sku_ids: list[str],
    start: date,
    end: date,
) -> pd.DataFrame:
    """List every date-depot-SKU in the range that has no inventory row.

    The rows are only listed. No zero-stock or zero-demand row is created.
    """
    all_keys = pd.MultiIndex.from_product(
        [pd.date_range(start, end, freq="D"), depot_ids, sku_ids],
        names=KEY_COLUMNS,
    )
    present_keys = pd.MultiIndex.from_frame(inventory[KEY_COLUMNS])
    missing = all_keys.difference(present_keys)
    return missing.to_frame(index=False).sort_values(KEY_COLUMNS).reset_index(drop=True)


def check_transfer_pairs(transfers: pd.DataFrame, depot_ids: list[str]) -> dict:
    """Check the transfer table covers each ordered pair of different depots once.

    Problems are reported, not fixed. The table is not used until the stretch goal.
    """
    pairs = list(zip(transfers["from_depot_id"], transfers["to_depot_id"]))
    expected = {(a, b) for a in depot_ids for b in depot_ids if a != b}
    seen = pd.Series(pairs).value_counts() if pairs else pd.Series(dtype=int)

    return {
        "missing_pairs": sorted(expected - set(pairs)),
        "duplicate_pairs": sorted(p for p, n in seen.items() if n > 1),
        "self_pairs": sorted({p for p in pairs if p[0] == p[1]}),
    }
