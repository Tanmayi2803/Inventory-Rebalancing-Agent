"""Demand and stock metrics for one analysis date D (blueprint section D).

Analysis is end of day on D, so D's own row is included. Only rows dated
on or before D are ever read, so later data cannot affect a past date.

Everything unavailable is <NA> (shown as JSON null later), never 0.
This module does NOT decide status or severity; that is Phase 3.
"""

from __future__ import annotations

from datetime import date

import pandas as pd

from app import config

PAIR_COLUMNS = ["depot_id", "sku_id"]


def to_timestamp(analysis_date: date | str | pd.Timestamp) -> pd.Timestamp:
    """Turn a date or 'YYYY-MM-DD' string into a midnight Timestamp."""
    return pd.Timestamp(analysis_date).normalize()


def all_pairs(depot_ids: list[str], sku_ids: list[str]) -> pd.MultiIndex:
    """Every depot-SKU combination (8 x 20 = 160 for the real data)."""
    return pd.MultiIndex.from_product([depot_ids, sku_ids], names=PAIR_COLUMNS)


# ---------------------------------------------------------------------------
# Demand window and average daily demand (ADD)
# ---------------------------------------------------------------------------


def demand_window(
    inventory: pd.DataFrame,
    analysis_date,
    depot_ids: list[str],
    sku_ids: list[str],
) -> pd.DataFrame:
    """Average daily demand for every depot-SKU pair on date D.

    Valid observation = a real, non-conflicting row with units_demanded present.
    Missing rows are not counted (not zero). A recorded zero IS counted.

    1. Primary: D-13..D. Use it if it has >= 10 valid observations.
    2. Otherwise fallback: D-29..D. Use it if it has >= 20 valid observations.
    3. Otherwise ADD is null. The count shown is the 30-day count (last tried).

    Returns one row per pair with columns:
      average_daily_demand, demand_window_days, demand_observation_count
    """
    d = to_timestamp(analysis_date)
    fallback_start = d - pd.Timedelta(days=config.FALLBACK_WINDOW_DAYS - 1)
    primary_start = d - pd.Timedelta(days=config.PRIMARY_WINDOW_DAYS - 1)

    in_range = (inventory["date"] >= fallback_start) & (inventory["date"] <= d)
    valid = in_range & ~inventory["has_conflict"] & inventory["units_demanded"].notna()
    rows = inventory.loc[valid, ["date", "depot_id", "sku_id", "units_demanded"]]
    in_primary = rows["date"] >= primary_start

    pairs = all_pairs(depot_ids, sku_ids)

    def count_and_sum(subset: pd.DataFrame) -> tuple[pd.Series, pd.Series]:
        grouped = subset.groupby(PAIR_COLUMNS)["units_demanded"]
        # A pair with no valid rows has 0 observations (a count, not demand).
        count = grouped.size().reindex(pairs, fill_value=0)
        total = grouped.sum().reindex(pairs, fill_value=0)
        return count, total

    primary_count, primary_sum = count_and_sum(rows[in_primary])
    fallback_count, fallback_sum = count_and_sum(rows)

    use_primary = primary_count >= config.PRIMARY_MIN_OBSERVATIONS
    use_fallback = ~use_primary & (fallback_count >= config.FALLBACK_MIN_OBSERVATIONS)

    result = pd.DataFrame(index=pairs)
    add = pd.Series(pd.NA, index=pairs, dtype="Float64")
    add[use_primary] = primary_sum[use_primary] / primary_count[use_primary]
    add[use_fallback] = fallback_sum[use_fallback] / fallback_count[use_fallback]
    result["average_daily_demand"] = add

    window = pd.Series(pd.NA, index=pairs, dtype="Int64")
    window[use_primary] = config.PRIMARY_WINDOW_DAYS
    window[use_fallback] = config.FALLBACK_WINDOW_DAYS
    result["demand_window_days"] = window

    # Primary count when the primary window is used; otherwise the 30-day count.
    result["demand_observation_count"] = (
        primary_count.where(use_primary, fallback_count).astype("Int64")
    )
    return result


# ---------------------------------------------------------------------------
# Single-day formulas. Each takes and returns pandas Series (one value per pair).
# ---------------------------------------------------------------------------


def unmet_demand(units_demanded: pd.Series, units_sold: pd.Series) -> pd.Series:
    """max(0, demanded - sold). Null if either input is missing."""
    return (units_demanded - units_sold).clip(lower=0).astype("Int64")


def unmet_demand_rate_pct(unmet: pd.Series, units_demanded: pd.Series) -> pd.Series:
    """unmet / demanded x 100. Null when demand is 0 or unknown. Evidence only."""
    usable = (units_demanded > 0).fillna(False)
    denominator = units_demanded.astype("Float64").where(usable)
    return unmet.astype("Float64") / denominator * 100


def _usable_add(add: pd.Series, closing: pd.Series) -> pd.Series:
    """True where ADD is above 0 and closing stock is known."""
    return ((add > 0) & closing.notna()).fillna(False)


def days_of_cover(closing: pd.Series, add: pd.Series) -> pd.Series:
    """closing / ADD. Null when ADD is 0 or null, or closing is null.

    Never treated as unlimited cover.
    """
    denominator = add.astype("Float64").where(_usable_add(add, closing))
    return closing.astype("Float64") / denominator


def target_stock(closing: pd.Series, add: pd.Series) -> pd.Series:
    """ADD x 30. Null when ADD is 0 or null, or closing is null (marked choice)."""
    target = add.astype("Float64") * config.OVERSTOCK_COVER_DAYS
    return target.where(_usable_add(add, closing))


def excess_stock(closing: pd.Series, target: pd.Series) -> pd.Series:
    """max(0, closing - target). Null whenever target is null."""
    return (closing.astype("Float64") - target).clip(lower=0)


def cover_to_shelf_life_pct(cover: pd.Series, shelf_life_days: pd.Series) -> pd.Series:
    """days of cover / stated shelf life x 100. Not remaining shelf life."""
    return cover / shelf_life_days.astype("Float64") * 100


def potential_shelf_life_exposure(cover_pct: pd.Series) -> pd.Series:
    """True only when the ratio is strictly above 100%. Null ratio -> False."""
    return (cover_pct > config.SHELF_LIFE_EXPOSURE_PCT).fillna(False).astype(bool)


# ---------------------------------------------------------------------------
# The inventory position on date D
# ---------------------------------------------------------------------------


def day_snapshot(
    inventory: pd.DataFrame,
    analysis_date,
    depot_ids: list[str],
    sku_ids: list[str],
) -> pd.DataFrame:
    """One row per depot-SKU with that pair's inventory values on date D.

    * A normal row is copied as it is (closing stock observed or reconstructed).
    * A pair with no row on D gets closing_source = "missing_record" and nulls.
    * A pair with conflicting rows on D gets has_conflict = True and nulls:
      the rows are not summed and neither one is picked.
    """
    d = to_timestamp(analysis_date)
    pairs = all_pairs(depot_ids, sku_ids)
    columns = [
        "analysis_closing_stock",
        "closing_source",
        "units_demanded",
        "units_sold",
    ]

    on_day = inventory[inventory["date"] == d]
    clean_rows = on_day[~on_day["has_conflict"]].set_index(PAIR_COLUMNS)[columns]
    snapshot = clean_rows.reindex(pairs)
    snapshot = snapshot.rename(columns={"analysis_closing_stock": "closing_stock"})

    conflict_pairs = pd.MultiIndex.from_frame(
        on_day.loc[on_day["has_conflict"], PAIR_COLUMNS].drop_duplicates()
    )
    snapshot["has_conflict"] = snapshot.index.isin(conflict_pairs)

    has_row = snapshot.index.isin(pd.MultiIndex.from_frame(on_day[PAIR_COLUMNS]))
    snapshot.loc[~has_row, "closing_source"] = config.CLOSING_MISSING_RECORD
    return snapshot


# ---------------------------------------------------------------------------
# Everything for one date
# ---------------------------------------------------------------------------


def demand_metrics_for_date(
    inventory: pd.DataFrame,
    skus: pd.DataFrame,
    analysis_date,
    depot_ids: list[str],
    sku_ids: list[str],
) -> pd.DataFrame:
    """All Phase 2 demand and stock metrics for every depot-SKU pair on date D.

    Comparisons later must use these unrounded values.
    """
    snapshot = day_snapshot(inventory, analysis_date, depot_ids, sku_ids)
    window = demand_window(inventory, analysis_date, depot_ids, sku_ids)
    m = snapshot.join(window)

    closing = m["closing_stock"]
    add = m["average_daily_demand"]

    m["unmet_demand"] = unmet_demand(m["units_demanded"], m["units_sold"])
    m["unmet_demand_rate_pct"] = unmet_demand_rate_pct(m["unmet_demand"], m["units_demanded"])
    m["days_of_cover"] = days_of_cover(closing, add)
    m["target_stock"] = target_stock(closing, add)
    m["excess_stock"] = excess_stock(closing, m["target_stock"])

    shelf_life = (
        skus.set_index("sku_id")["shelf_life_days"]
        .reindex(m.index.get_level_values("sku_id"))
        .to_numpy()
    )
    m["shelf_life_days"] = pd.array(shelf_life, dtype="Int64")
    m["cover_to_shelf_life_pct"] = cover_to_shelf_life_pct(
        m["days_of_cover"], m["shelf_life_days"]
    )
    m["potential_shelf_life_exposure"] = potential_shelf_life_exposure(
        m["cover_to_shelf_life_pct"]
    )
    return m
