"""Read the five source CSVs into Pandas and validate them.

The CSV files are opened read-only. Every change (type conversion,
deduplication, reconstruction) happens on in-memory DataFrames.

Startup stops with a DataValidationError when:
  * a required column is missing,
  * a date cannot be parsed,
  * a number cannot be parsed,
  * an inventory, purchase-order or transfer row names an unknown depot or SKU.

Blank inventory quantities (for example closing_stock) are kept as
missing values (pandas <NA>). They are never turned into zero.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

import pandas as pd

from app import cleaning, config


class DataValidationError(Exception):
    """Raised when a source file cannot be used safely."""


# ---------------------------------------------------------------------------
# Small parsing helpers
# ---------------------------------------------------------------------------


def _read_csv_as_text(path: Path, required_columns: list[str]) -> pd.DataFrame:
    """Read a CSV with every value as text, so we control all conversions."""
    if not path.exists():
        raise DataValidationError(f"{path.name}: file not found at {path}")

    # keep_default_na=False: a blank stays "" here, and we decide below
    # whether a blank is allowed. Nothing is silently converted.
    df = pd.read_csv(path, dtype=str, keep_default_na=False)
    df.columns = [c.strip() for c in df.columns]

    missing = [c for c in required_columns if c not in df.columns]
    if missing:
        raise DataValidationError(f"{path.name}: missing required column(s) {missing}")

    # Trim surrounding spaces from every text value.
    for col in df.columns:
        df[col] = df[col].str.strip()
    return df


def _parse_dates(df: pd.DataFrame, column: str, file_name: str, allow_blank: bool) -> None:
    """Convert a YYYY-MM-DD text column to calendar dates (in place)."""
    text = df[column]
    blank = text == ""
    if blank.any() and not allow_blank:
        raise DataValidationError(
            f"{file_name}: column '{column}' has {int(blank.sum())} blank date(s)"
        )

    parsed = pd.to_datetime(text.where(~blank), format="%Y-%m-%d", errors="coerce")
    failed = parsed.isna() & ~blank
    if failed.any():
        examples = text[failed].head(3).tolist()
        raise DataValidationError(
            f"{file_name}: column '{column}' has unparseable date(s), e.g. {examples}"
        )
    df[column] = parsed


def _parse_numbers(
    df: pd.DataFrame,
    column: str,
    file_name: str,
    allow_blank: bool,
    integer: bool = True,
) -> None:
    """Convert a numeric text column (in place).

    Integers use the nullable 'Int64' type so a blank becomes <NA>, not 0.
    """
    text = df[column]
    blank = text == ""
    if blank.any() and not allow_blank:
        raise DataValidationError(
            f"{file_name}: column '{column}' has {int(blank.sum())} blank value(s)"
        )

    numbers = pd.to_numeric(text.where(~blank), errors="coerce")
    failed = numbers.isna() & ~blank
    if failed.any():
        examples = text[failed].head(3).tolist()
        raise DataValidationError(
            f"{file_name}: column '{column}' has non-numeric value(s), e.g. {examples}"
        )

    if integer:
        present = numbers.dropna()
        if not (present == present.round()).all():
            raise DataValidationError(
                f"{file_name}: column '{column}' must contain whole numbers"
            )
        df[column] = numbers.astype("Int64")
    else:
        df[column] = numbers.astype("Float64")


def _require_non_blank_ids(df: pd.DataFrame, columns: list[str], file_name: str) -> None:
    for col in columns:
        blank = df[col] == ""
        if blank.any():
            raise DataValidationError(
                f"{file_name}: column '{col}' has {int(blank.sum())} blank id(s)"
            )


def _require_unique(df: pd.DataFrame, column: str, file_name: str) -> None:
    dupes = df[column][df[column].duplicated()].unique().tolist()
    if dupes:
        raise DataValidationError(f"{file_name}: duplicate {column} value(s) {dupes}")


def _require_known_ids(
    df: pd.DataFrame, column: str, known: set[str], file_name: str
) -> None:
    unknown = sorted(set(df[column]) - known)
    if unknown:
        raise DataValidationError(f"{file_name}: unknown {column} value(s) {unknown}")


# ---------------------------------------------------------------------------
# Loading each file
# ---------------------------------------------------------------------------


def load_depots(data_dir: Path) -> pd.DataFrame:
    name = config.DEPOTS_FILE
    df = _read_csv_as_text(data_dir / name, config.DEPOT_COLUMNS)
    _require_non_blank_ids(df, ["depot_id"], name)
    _require_unique(df, "depot_id", name)
    _parse_numbers(df, "storage_capacity_units", name, allow_blank=False)
    _parse_numbers(df, "replenishment_lead_time_days", name, allow_blank=False)
    return df


def load_skus(data_dir: Path) -> pd.DataFrame:
    name = config.SKUS_FILE
    df = _read_csv_as_text(data_dir / name, config.SKU_COLUMNS)
    _require_non_blank_ids(df, ["sku_id"], name)
    _require_unique(df, "sku_id", name)
    _parse_numbers(df, "unit_cost_inr", name, allow_blank=False, integer=False)
    _parse_numbers(df, "shelf_life_days", name, allow_blank=False)
    _parse_numbers(df, "case_size", name, allow_blank=False)
    return df


def load_inventory(data_dir: Path, depot_ids: set[str], sku_ids: set[str]) -> pd.DataFrame:
    name = config.INVENTORY_FILE
    df = _read_csv_as_text(data_dir / name, config.INVENTORY_COLUMNS)
    _require_non_blank_ids(df, ["depot_id", "sku_id"], name)
    _require_known_ids(df, "depot_id", depot_ids, name)
    _require_known_ids(df, "sku_id", sku_ids, name)
    _parse_dates(df, "date", name, allow_blank=False)
    for col in config.INVENTORY_QUANTITY_COLUMNS:
        # Blanks are allowed and stay <NA> (unknown). Never zero.
        _parse_numbers(df, col, name, allow_blank=True)
    return df


def load_purchase_orders(
    data_dir: Path, depot_ids: set[str], sku_ids: set[str]
) -> pd.DataFrame:
    name = config.PURCHASE_ORDERS_FILE
    df = _read_csv_as_text(data_dir / name, config.PURCHASE_ORDER_COLUMNS)
    _require_non_blank_ids(df, ["po_id", "depot_id", "sku_id"], name)
    _require_known_ids(df, "depot_id", depot_ids, name)
    _require_known_ids(df, "sku_id", sku_ids, name)
    _parse_dates(df, "order_date", name, allow_blank=False)
    _parse_dates(df, "expected_arrival_date", name, allow_blank=False)
    # Blank actual arrival = not arrived by 30 Nov. Kept as NaT.
    _parse_dates(df, "actual_arrival_date", name, allow_blank=True)
    _parse_numbers(df, "quantity", name, allow_blank=False)
    return df


def load_transfers(data_dir: Path, depot_ids: set[str]) -> pd.DataFrame:
    """Loaded and checked only. Transfers are not used until the stretch goal."""
    name = config.TRANSFERS_FILE
    df = _read_csv_as_text(data_dir / name, config.TRANSFER_COLUMNS)
    _require_non_blank_ids(df, ["from_depot_id", "to_depot_id"], name)
    _require_known_ids(df, "from_depot_id", depot_ids, name)
    _require_known_ids(df, "to_depot_id", depot_ids, name)
    _parse_numbers(df, "distance_km", name, allow_blank=False)
    _parse_numbers(df, "transfer_cost_per_unit_inr", name, allow_blank=False, integer=False)
    _parse_numbers(df, "transfer_lead_time_days", name, allow_blank=False)
    return df


# ---------------------------------------------------------------------------
# Load + clean everything once at startup
# ---------------------------------------------------------------------------


@dataclass
class CleanData:
    """Everything later phases need, held in memory."""

    inventory: pd.DataFrame
    purchase_orders: pd.DataFrame
    depots: pd.DataFrame
    skus: pd.DataFrame
    transfers: pd.DataFrame
    raw_inventory_row_count: int
    duplicate_rows_removed: pd.DataFrame
    conflicting_keys: pd.DataFrame
    missing_records: pd.DataFrame
    transfer_pair_issues: dict
    analysis_start: date
    analysis_end: date
    depot_ids: list[str] = field(default_factory=list)
    sku_ids: list[str] = field(default_factory=list)

    def quality_summary(self) -> dict:
        """Counts used by the health check and the README."""
        inv = self.inventory
        source = inv["closing_source"]
        return {
            "raw_inventory_rows": self.raw_inventory_row_count,
            "clean_inventory_rows": len(inv),
            "exact_duplicate_rows_removed_total": len(self.duplicate_rows_removed),
            "conflicting_keys": len(self.conflicting_keys),
            "observed_closing_rows": int((source == config.CLOSING_OBSERVED).sum()),
            "reconstructed_closing_rows": int((source == config.CLOSING_RECONSTRUCTED).sum()),
            "unavailable_closing_rows": int((source == config.CLOSING_UNAVAILABLE).sum()),
            "identity_mismatch_rows": int(inv["identity_mismatch"].sum()),
            "missing_inventory_records": len(self.missing_records),
        }


def load_and_clean(data_dir: Path | str = config.DATA_DIR) -> CleanData:
    """Read all five CSVs, validate them, and clean the inventory in memory."""
    data_dir = Path(data_dir)

    depots = load_depots(data_dir)
    skus = load_skus(data_dir)
    depot_id_set = set(depots["depot_id"])
    sku_id_set = set(skus["sku_id"])

    raw_inventory = load_inventory(data_dir, depot_id_set, sku_id_set)
    purchase_orders = load_purchase_orders(data_dir, depot_id_set, sku_id_set)
    transfers = load_transfers(data_dir, depot_id_set)

    if raw_inventory.empty:
        raise DataValidationError(f"{config.INVENTORY_FILE}: no inventory rows")

    depot_ids = sorted(depot_id_set)
    sku_ids = sorted(sku_id_set)

    inventory, removed = cleaning.remove_exact_duplicates(raw_inventory)
    inventory, conflicts = cleaning.flag_conflicting_keys(inventory)
    inventory = cleaning.add_closing_stock_source(inventory)
    inventory = cleaning.check_movement_identity(inventory)

    analysis_start = inventory["date"].min().date()
    analysis_end = inventory["date"].max().date()
    missing = cleaning.find_missing_records(
        inventory, depot_ids, sku_ids, analysis_start, analysis_end
    )

    return CleanData(
        inventory=inventory,
        purchase_orders=purchase_orders,
        depots=depots,
        skus=skus,
        transfers=transfers,
        raw_inventory_row_count=len(raw_inventory),
        duplicate_rows_removed=removed,
        conflicting_keys=conflicts,
        missing_records=missing,
        transfer_pair_issues=cleaning.check_transfer_pairs(transfers, depot_ids),
        analysis_start=analysis_start,
        analysis_end=analysis_end,
        depot_ids=depot_ids,
        sku_ids=sku_ids,
    )
