"""Data-quality report behind README section 4.

Run from the backend folder:
    .venv/bin/python scripts/data_quality_report.py

Each count is taken from the engine (load_and_clean) AND recomputed
independently from the raw CSV files with plain pandas, and the two are
compared (OK / MISMATCH). The CSV files are only read, never written.
Exits with status 1 if any pair does not match.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pandas as pd  # noqa: E402

from app import config, purchase_orders as po  # noqa: E402
from app.data_loader import load_and_clean  # noqa: E402

c = load_and_clean()
q = c.quality_summary()
D = config.DATA_DIR
raw = pd.read_csv(D / config.INVENTORY_FILE, dtype=str, keep_default_na=False)
rows = []
def fact(name, engine, independent):
    rows.append((name, engine, independent, "OK" if engine == independent else "MISMATCH"))

# Inventory size and duplicates
fact("raw inventory rows", q["raw_inventory_rows"], len(raw))
dup = raw.duplicated()
fact("exact duplicate rows removed", q["exact_duplicate_rows_removed_total"], int(dup.sum()))
dedup = raw[~dup]
fact("clean inventory rows", q["clean_inventory_rows"], len(dedup))
key = ["date", "depot_id", "sku_id"]
fact("conflicting date-depot-SKU keys", q["conflicting_keys"], int(dedup.duplicated(key).sum()))
print("duplicate dates:", sorted(raw[dup]["date"].value_counts().items()))

# Blank closing stock and reconstruction
num = dedup.copy()
for col in config.INVENTORY_QUANTITY_COLUMNS:
    num[col] = pd.to_numeric(num[col].replace("", None))
blank = num["closing_stock"].isna()
fact("blank closing stock rows", q["reconstructed_closing_rows"] + q["unavailable_closing_rows"], int(blank.sum()))
fact("reconstructed closing rows", q["reconstructed_closing_rows"],
     int((blank & num[["opening_stock", "units_received", "units_sold"]].notna().all(axis=1)).sum()))
fact("unavailable closing rows", q["unavailable_closing_rows"],
     int((blank & num[["opening_stock", "units_received", "units_sold"]].isna().any(axis=1)).sum()))
num["date"] = pd.to_datetime(num["date"])
nxt = num[key + ["opening_stock"]].copy(); nxt["date"] -= pd.Timedelta(days=1)
nxt = nxt.rename(columns={"opening_stock": "next_opening"})
rec = num[blank].merge(nxt, on=key, how="left")
rec["est"] = rec["opening_stock"] + rec["units_received"] - rec["units_sold"]
have_next = rec["next_opening"].notna()
print(f"reconstructed rows with a next day: {int(have_next.sum())}; equal to next opening: "
      f"{int((rec.loc[have_next, 'est'] == rec.loc[have_next, 'next_opening']).sum())}")
print("reconstructed on 2026-11-30:", int((rec["date"] == "2026-11-30").sum()),
      "| on 2026-09-15:", rec[rec["date"] == "2026-09-15"][key + ["est"]].astype(str).values.tolist())
obs = num[~blank]
ident = obs["opening_stock"] + obs["units_received"] - obs["units_sold"] != obs["closing_stock"]
fact("identity mismatches (observed closing)", q["identity_mismatch_rows"], int(ident.sum()))
for col in ["opening_stock", "units_received", "units_demanded", "units_sold"]:
    print(f"blank {col}: {int(num[col].isna().sum())}")
print("units_sold > units_demanded:", int((num["units_sold"] > num["units_demanded"]).sum()),
      "| negative values:", int((num[config.INVENTORY_QUANTITY_COLUMNS] < 0).sum().sum()),
      "| recorded demand 0:", int((num["units_demanded"] == 0).sum()))

# Missing combinations
dates = pd.date_range(num["date"].min(), num["date"].max())
grid = pd.MultiIndex.from_product([dates, c.depot_ids, c.sku_ids], names=key)
present = pd.MultiIndex.from_frame(num[key])
missing = grid.difference(present).to_frame(index=False)
fact("missing date-depot-SKU records", q["missing_inventory_records"], len(missing))
print("date range:", dates.min().date(), "to", dates.max().date(), f"({len(dates)} days x 8 x 20 = {len(grid)})")
print("missing by depot and date:", missing.groupby(["depot_id", "date"]).size().to_dict())

# Purchase orders
rawpo = pd.read_csv(D / config.PURCHASE_ORDERS_FILE, dtype=str, keep_default_na=False)
fact("purchase orders", len(c.purchase_orders), len(rawpo))
fact("orders with blank actual_arrival_date", int(c.purchase_orders["actual_arrival_date"].isna().sum()),
     int((rawpo["actual_arrival_date"] == "").sum()))
pa = pd.to_datetime(rawpo["actual_arrival_date"].replace("", None)); pe = pd.to_datetime(rawpo["expected_arrival_date"])
print("arrived later than expected:", int((pa > pe).sum()), "| on time:", int((pa == pe).sum()),
      "| earlier:", int((pa < pe).sum()))
print("blank actual date with expected after 2026-11-30:", int(((rawpo["actual_arrival_date"] == "") & (pe > "2026-11-30")).sum()),
      "| on or before:", int(((rawpo["actual_arrival_date"] == "") & (pe <= "2026-11-30")).sum()))
print("30 Nov PO buckets (engine):", po.status_counts(po.classify_orders(c.purchase_orders, "2026-11-30")))
print("PO001946:", rawpo[rawpo["po_id"] == "PO001946"].to_dict("records"))

# Transfers
rawtr = pd.read_csv(D / config.TRANSFERS_FILE, dtype=str, keep_default_na=False)
print("transfer rows:", len(rawtr), "| engine pair issues:", c.transfer_pair_issues)

print()
for r in rows:
    print(f"{r[3]:9} {r[0]:42} engine={r[1]!s:6} independent={r[2]}")

sys.exit(0 if all(r[3] == "OK" for r in rows) else 1)
