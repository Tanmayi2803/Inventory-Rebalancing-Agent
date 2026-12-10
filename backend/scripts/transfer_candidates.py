"""Transfer candidates and suggestions behind the README (Phase 7, stretch goal).

Run from the backend folder:
    .venv/bin/python scripts/transfer_candidates.py

A candidate is a Stockout or Stockout Risk row whose SKU is in Overstock at
another depot on the same date. Suggestions apply the initial assumptions
T1-T8 (app/transfers.py). The CSV files are only read.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pandas as pd  # noqa: E402

from app import config  # noqa: E402
from app.analysis import analyze_date  # noqa: E402
from app.data_loader import load_and_clean  # noqa: E402
from app.transfers import suggest_transfers  # noqa: E402

FIRST_ASSESSABLE = "2026-06-10"   # 1-9 June: all pairs Not Assessable


def main() -> None:
    data = load_and_clean()
    days = [d.date().isoformat() for d in pd.date_range(FIRST_ASSESSABLE, data.analysis_end)]
    candidate_dates = candidate_rows = suggestion_dates = suggestion_count = 0
    for day in days:
        result = analyze_date(data, day)
        rows = result["rows"]
        overstock_skus = {r["sku_id"] for r in rows if r["main_status"] == config.STATUS_OVERSTOCK}
        needy = [r for r in rows
                 if r["main_status"] in config.TRANSFER_RECEIVER_STATUSES
                 and r["sku_id"] in overstock_skus]
        candidate_rows += len(needy)
        candidate_dates += bool(needy)
        n = len(suggest_transfers(result, data)["suggestions"])
        suggestion_count += n
        suggestion_dates += bool(n)

    print(f"Dates checked: {days[0]} to {days[-1]} ({len(days)} dates)")
    print(f"Dates with at least one same-SKU candidate: {candidate_dates}")
    print(f"Stockout / Stockout Risk rows with a same-SKU Overstock donor: {candidate_rows}")
    print(f"Dates with at least one suggestion: {suggestion_dates}")
    print(f"Suggestions in total: {suggestion_count}")
    print(f"Transfer routes: {len(data.transfers)}; lead times "
          f"{sorted(int(x) for x in data.transfers['transfer_lead_time_days'].unique())} days; "
          f"cost {data.transfers['transfer_cost_per_unit_inr'].min()}-"
          f"{data.transfers['transfer_cost_per_unit_inr'].max()} INR per unit")

    end = data.analysis_end.isoformat()
    out = suggest_transfers(analyze_date(data, end), data)
    print(f"\n{end}: {out['receivers_total']} Stockout / Stockout Risk rows, "
          f"{out['receivers_with_same_sku_donor']} with a same-SKU donor, "
          f"{len(out['suggestions'])} suggestions")
    for s in out["suggestions"]:
        print(f"  {s['rank']}. {s['sku_id']} {s['sku_name']}: {s['from_depot_id']} {s['from_city']} "
              f"-> {s['to_depot_id']} {s['to_city']}, {s['quantity_units']} units "
              f"({s['cases']} cases of {s['case_size']}), lead {s['transfer_lead_time_days']} d, "
              f"arrives {s['arrival_date']}, {s['timing']}, "
              f"{s['cost_per_unit_inr']} INR/unit, total {s['total_cost_inr']:.2f} INR")


if __name__ == "__main__":
    main()
