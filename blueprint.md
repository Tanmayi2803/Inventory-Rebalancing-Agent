The revised blueprint is below. It follows the decision reference, which is the source of truth wherever it adds to or tightens the assignment. Where that reference is silent, the choices are marked for approval. The corrections in this round are listed at the end. No project files were modified.

**Mandatory for the first build:** rule-based end-of-day analysis, data cleaning, FastAPI, React, and a backend Gemini explanation. If Gemini fails, the analysis still returns and the UI shows that the AI summary is unavailable.

**Stretch, deferred until that core is validated:** transfer recommendations. `depot_transfers.csv` is loaded and checked only.

**Excluded by the decision reference:** a 20% unmet-demand severity cutoff, any shelf-life warning below 100% of stated shelf life, 80/90/100% capacity bands, days of cover as the stockout-risk rule, treating missing values as zero, Gemini changing a classification, and the frontend calling Gemini.

**Choices where the reference is silent, marked for approval:**

- Forecast demand on each projected day is the flat average daily demand.
- The horizon is D+1 through D+(lead time + 2).
- A non-AI fallback summary is always shown when Gemini fails. The PDF says a Python-generated fallback may be shown.
- Conflicting rows are Not Assessable. The PDF says to investigate them and does not name a status.
- Reconstructed closing stock counts toward a complete depot capacity total and is counted separately from observed stock.
- Severity is null for Stockout Risk and for Healthy / Normal.
- When closing stock is at or below 0 and unmet demand is unknown, severity is High, and the row also carries a warning. The High classification matches the PDF wording (“no confirmed unmet demand”). The warning is the added part to confirm.
- Stockout is unknown, the main status is Not Assessable, and Stockout Risk is not evaluated, when closing stock or unmet demand is unavailable and neither side of the Stockout condition is established.
- Average daily demand of 0 with stock above 0 gives Not Assessable, not Healthy / Normal.
- Target and excess stock are null when average daily demand is 0, although the PDF formula alone would give excess equal to closing stock.

**Gating:** Approval of the blueprint unlocks Phases 1–2. Open points 1–3 gate Phase 3 (projection). Point 4 gates only the consecutive-days field. Point 5 gates only the extra warning on unconfirmed stockouts; the High severity is already defined by the PDF. The marked choices that change classification (unknown Stockout, zero demand, null target and excess) must also be approved before Phase 3.

---

## A. Architecture and folder structure

Python owns every number, purchase-order decision, projection, status, and severity. FastAPI validates the date, runs that engine, and returns JSON. React only displays that JSON. Gemini receives a compact copy of the Python result and writes prose. If Gemini fails, the same Python result still renders. Showing a rule-based fallback alongside the unavailable message is the marked choice above.

```
Inventory_Rebalancing_Task/
├── PROBLEM_STATEMENT.md
├── Inventory_Rebalancing_Agent_Final_Decision_Reference.pdf
├── data/                          # original CSVs, never rewritten
├── backend/
│   ├── requirements.txt
│   ├── .env.example
│   ├── app/
│   │   ├── main.py                # FastAPI routes, CORS, startup load
│   │   ├── config.py              # named constants and env settings
│   │   ├── schemas.py             # response models; null, never NaN
│   │   ├── data_loader.py         # read five CSVs once at startup
│   │   ├── cleaning.py            # exact dedup, reconstruction, conflicts
│   │   ├── demand.py              # window, average daily demand (ADD), unmet demand, days of cover
│   │   ├── purchase_orders.py     # eligibility as of date D
│   │   ├── projection.py          # daily projected stock
│   │   ├── classification.py      # status, severity, precedence
│   │   ├── analysis.py            # one date → full result
│   │   ├── summaries.py           # Python fallback text
│   │   └── gemini_client.py       # explanation call only
│   └── tests/
├── frontend/
│   ├── package.json
│   └── src/
│       ├── api.js
│       ├── App.jsx
│       └── components/
│           ├── DateControl.jsx
│           ├── StatusCards.jsx
│           ├── CapacityContext.jsx
│           ├── Filters.jsx
│           ├── InventoryTable.jsx
│           ├── RowDetail.jsx
│           └── AiSummary.jsx
├── examples/                      # saved 30 Nov 2026 output, created after the engine works
└── README.md
```

Named constants live in `config.py` and nowhere else: primary window 14 and minimum 10 observations, fallback window 30 and minimum 20, overstock cover threshold 30, overstock severity bounds 45 and 60, risk buffer 2 days, and N, the maximum number of rows sent to Gemini (value to be chosen at approval). They are planning assumptions, not a settings screen and not request parameters.

No database, login, Docker requirement, microservice split, or forecasting service.

---

## B. Data loading

On startup, FastAPI reads all five CSVs into Pandas and keeps them in memory. The files on disk stay as they are.

| File | Role in the core app |
|---|---|
| `daily_inventory.csv` | Daily position, demand, sales, receipts |
| `purchase_orders.csv` | Arrived, planned, and overdue orders as of the selected date |
| `depots.csv` | City, region, storage capacity, replenishment lead time |
| `skus.csv` | Name, category, shelf life. Unit cost and case size are loaded and not used in any classification formula |
| `depot_transfers.csv` | Schema and depot-pair validation only, until the stretch goal |

Dates are parsed as calendar dates. A failed parse, a missing required column, or an unknown depot or SKU id stops startup with an explicit error. After cleaning, the loader exposes the analysis range 2026-06-01 through 2026-11-30, the depot list, and the SKU list.

---

## C. Data-quality handling

Cleaning runs once at load, before any metric.

**Exact duplicates.** Compare the full inventory row. Drop exact copies, keep one, and record how many rows were removed. In this dataset that count is 15, including one on 2026-11-30 for D06 / S003. There are 0 non-identical rows that share a date, depot, and SKU.

**Conflicting rows.** If the same date, depot, and SKU ever disagree, do not sum them and do not pick one. That combination is Not Assessable and the conflict is reported. This is a blueprint choice: the PDF says to investigate and does not name a status. This dataset has no such rows.

**Closing stock.** A blank is unknown, not zero. If `opening_stock`, `units_received`, and `units_sold` are all present:

`estimated closing stock = opening stock + units received - units sold`

Store that value separately, keep the original blank, and set `closing_source = reconstructed`. Otherwise do not reconstruct, set the analysis closing stock to null, and set `closing_source = unavailable`. Observed values use `closing_source = observed`. A missing inventory record uses `closing_source = missing_record` and a null closing stock. It is not given a reconstructed value and it is not zero.

All 58 blank closings in this file have those three inputs, and each reconstructed value matches the next day’s opening stock. None of the 58 is on 30 November. One is on 15 September: D05 / S006, opening 314, received 0, sold 19, so reconstructed closing is 295.

**Missing combinations.** A missing date–depot–SKU row is unknown. Do not create a zero-demand or zero-stock row. The engine still returns that combination as Not Assessable, with `closing_source = missing_record`. Indore (D07) has no rows on 2026-09-21 or 2026-09-22 (20 SKUs each day). A recorded demand of 0 remains a real observation.

**Identity check.** Where closing stock is present, flag a data-quality warning if `opening + received - sold` does not equal it. Do not silently overwrite an observed closing stock. In the current file, every populated closing stock satisfies that identity, and where the next day exists, its opening stock equals that closing stock.

---

## D. Inventory calculations

Analysis is end of day on the selected date D. The current position is that day’s closing stock, observed or reconstructed. Same-day `units_received` and purchase orders already arrived by D are already inside that closing stock and are not added again.

Only rows and facts dated on or before D are inputs. Later inventory, later demand, and later actual arrival dates are ignored. They may be used only in a test that checks a past run, never inside the run.

### Demand window

The window includes D, because the run is end of day.

| Step | Rule |
|---|---|
| Primary | D−13 through D (14 calendar days). Use it when it contains at least 10 valid observations |
| Fallback | D−29 through D (30 calendar days), only when the primary window has fewer than 10 valid observations. Use it when it contains at least 20 valid observations |
| Otherwise | Average daily demand is null. Demand-dependent metrics are unavailable |

A valid observation is a real row whose `units_demanded` is present. A missing row is not counted and is not treated as zero. A recorded zero is counted.

`average daily demand = sum of units_demanded over valid observations / number of valid observations`

The 14-day window is the agreed balance of recency and stability. It is not described as the most accurate forecast window.

On 2026-06-01 the primary window has one observation, so demand-dependent metrics are unavailable. Stockout can still be decided from closing stock and unmet demand. On 2026-06-09 a complete pair has 9 observations, so average daily demand is null. On 2026-06-10 it has 10, so the primary window is used for the first time. After 10 June the real file does not fall below 10 observations in the primary window, so the 30-day fallback is not exercised by the real dates after that. The fallback is tested with a synthetic fixture.

### Unmet demand

Inputs: `units_demanded`, `units_sold`. If either is missing, unmet demand and the rate are null.

`unmet demand = max(0, units demanded − units sold)`

`unmet-demand rate = unmet demand / units demanded × 100` when units demanded is greater than 0. When demand is 0, the rate is null. The rate is evidence only. It does not set severity.

### Days of cover, target, excess

Inputs: analysis closing stock and average daily demand.

`days of cover = closing stock / average daily demand`

If average daily demand is 0 or null, or closing stock is null, days of cover is null. It is not treated as unlimited cover.

`target stock = average daily demand × 30`

`excess stock = max(0, closing stock − target stock)`

Target stock and excess stock are null when closing stock is null or average daily demand is null or 0. This keeps them consistent with days of cover. This is a marked choice: the PDF formula alone would give excess equal to closing stock when demand is 0.

### Shelf life

Shown on every Overstock row:

`cover as % of stated shelf life = days of cover / sku shelf_life_days × 100`

`potential_shelf_life_exposure = true` only when days of cover is greater than `shelf_life_days` (ratio above 100%). The label is exactly “Potential shelf-life exposure”. Equal to shelf life does not trigger it. The result is not called expired, and it is not remaining shelf life. The file has no batch age or expiry date.

### Depot capacity

`capacity utilisation = total analysis closing stock across that depot’s SKUs / storage_capacity_units × 100`

This is depot context only. It does not set a SKU’s status or severity. If any of the 20 SKUs is missing, or its closing stock cannot be reconstructed, utilisation is `incomplete` and the percentage is null. The known subtotal and the missing count are still returned. Missing stock is not filled with zero.

Reconstructed closings count toward a complete depot total and are counted separately so they are not shown as observed. That inclusion is a marked choice where the PDF is silent. If any SKU is missing or cannot be reconstructed, the depot stays `incomplete` even when other SKUs were reconstructed.

### Projection inputs

`risk horizon days = replenishment_lead_time_days + 2`

| Depot | Lead time | Horizon |
|---|---|---|
| D02 Pune | 2 | 4 |
| D01, D03, D05, D06 | 3 | 5 |
| D04, D07, D08 | 4 | 6 |

The position on D is the analysis closing stock. It is not projected again. The engine projects D+1 through D+horizon, one day at a time. That horizon count is open point 3.

`forecast demand(t) = average daily demand` for each of those days. That is the only demand rate defined in the decision reference. Using it as a flat daily forecast is open point 1.

Eligible receipts on day t are the sum of quantities of purchase orders that the eligibility rules place on expected arrival date t. Receipts are not treated as available before that date.

`projected EOD stock(t) = projected EOD stock(t−1) + eligible receipts(t) − forecast demand(t)`

with `projected EOD stock(D) = analysis closing stock`.

Whether the risk trigger uses that end-of-day figure, or the balance after forecast demand and before the receipt, is open point 2. Phase 3 waits on points 1–3.

### Consecutive days out

Supporting evidence only. The proposed lookback is open point 4 and does not affect status. It is not implemented until that point is approved.

### Reason

Each row gets a Python reason that names the condition and the numbers used. Gemini does not write this field.

---

## E. Purchase orders as of date D

Evaluate in this order.

| Condition as of D | Treatment |
|---|---|
| `order_date` > D | Unknown on D. Exclude |
| `actual_arrival_date` is present and ≤ D | Arrived. Do not add the quantity to closing stock or to future receipts |
| `order_date` ≤ D, `expected_arrival_date` > D, and there is no actual arrival on or before D | Planned incoming. Add the quantity on the expected arrival date inside the projection. It is not available stock and not guaranteed |
| `order_date` ≤ D, `expected_arrival_date` ≤ D, and there is no actual arrival on or before D | Overdue/unconfirmed. Exclude from available stock and from projected receipts |

An actual arrival after D is invisible while analysing D. It must not move the expected date, mark the order arrived, or change the historical result.

`days overdue = D − expected arrival date`, only for the overdue/unconfirmed group.

| Days overdue | Label |
|---|---|
| 0 | Due today |
| 1–2 | Late 1–2 days |
| greater than 2 | Late more than 2 days |

These labels are descriptive. The text must not say the order is stuck or in transit. There is no shipment-status field. Expected dates are not a history of revisions; if a date was edited later, the earlier value cannot be recovered. Document that limitation.

As of 2026-11-30 the file sorts into 2,257 arrived, 51 planned incoming, and 10 overdue/unconfirmed. No order has an order date after 30 November. The 10 overdue orders are:

| Label | Orders |
|---|---|
| Due today | PO000074 D01 S005 780; PO000181 D01 S012 456; PO001534 D06 S005 620; PO001649 D06 S013 144 |
| Late 1–2 days | PO001061 D04 S013 168; PO001298 D05 S009 528; PO002241 D08 S014 260 |
| Late more than 2 days | PO000135 D01 S009 720 (4 days); PO000592 D02 S020 396 (8 days); PO000059 D01 S004 1068 (22 days) |

PO000834 (D03 S017, ordered 2026-11-20, expected 2026-12-01, actual blank) is planned incoming on 1 December even though the gap is 11 days rather than D03’s usual 3-day lead time. Eligibility follows the dates, not the master lead time.

Worked leakage case for PO001946 (D07 S014, ordered 2026-09-17, expected 2026-09-21, actual 2026-09-22, quantity 220):

- On 20 September it is planned incoming on 21 September. The actual date 22 September is not used.
- On 21 September the expected date has passed and the actual date is still in the future, so it is overdue/unconfirmed and is left out of the projection. (D07 also has no rows on 21 September, so the pair is Not Assessable anyway; the PO classification matters on the order level and for the 20 September run.)
- On 22 September it has arrived. D07 has no inventory row that day, so the SKU is Not Assessable. The arrived quantity is not turned into a stock balance.

---

## F. Status, severity, and precedence

### Stockout

`stockout = (analysis closing stock ≤ 0) OR (unmet demand > 0)`

Either side is enough. Positive closing stock does not cancel unmet demand. Show closing stock and unmet demand separately.

Stockout is false only when closing stock is known and above 0 and unmet demand is known and 0. If either input is unavailable and neither side of the condition is established, Stockout is unknown and the main status is Not Assessable (unless a conflict or missing record already applies).

Stockout is unknown in three cases: (a) closing stock unavailable and unmet demand 0; (b) closing stock above 0 and unmet demand null; (c) both unavailable.

| Severity | Condition |
|---|---|
| Critical | Confirmed unmet demand > 0 |
| High | Closing stock ≤ 0 and there is no confirmed unmet demand |

Both true at once is Critical. There is no 20% rate cutoff.

A stockout can be reported when another field is missing, as long as one side of the condition is established. Reconstructed closing stock may satisfy `≤ 0`, with `closing_source = reconstructed`.

The PDF defines High as closing stock at or below 0 with no confirmed unmet demand. That wording covers an unknown unmet-demand value. The blueprint uses High in that case and also attaches a warning that unmet demand could not be confirmed. Confirm the added warning (open point 5). It does not block Phases 1–2 or the projection work in Phase 3.

### Stockout risk

Assess Stockout Risk only when Stockout is false. When Stockout is unknown, the main status is Not Assessable and Stockout Risk is not evaluated. Days of cover is not the risk rule.

Flag Stockout Risk when projected stock reaches 0 or below on a day in the horizon. The boundary is `≤ 0`. This is a watch list, not a prediction that a stockout will happen. No risk severity scale was approved. Null severity for Stockout Risk is a marked choice.

The projection is unavailable when closing stock is null or average daily demand is null. Average daily demand of 0 is computable: forecast demand is 0, so stock does not fall unless it is already at or below 0, which would already be Stockout. Days of cover stays null, so Overstock cannot be confirmed. Target and excess are also null in that case (section D).

### Overstock

`overstock = days of cover > 30`

Exactly 30 is not overstock. The 30-day figure is an initial planning assumption, not a company target.

| Severity | Days of cover |
|---|---|
| Low | greater than 30 and at most 45 |
| Medium | greater than 45 and at most 60 |
| High | greater than 60 |

### Precedence

| Priority | Main status |
|---|---|
| 1 | Stockout |
| 2 | Stockout Risk |
| 3 | Overstock |
| 4 | Healthy / Normal |

Use **Not Assessable** when the information is not enough for a reliable status. Healthy / Normal is used only when Stockout is false, Stockout Risk was evaluated and is false, and Overstock was evaluated and is false. Null severity for Healthy / Normal is a marked choice.

If average daily demand is 0, closing stock is known and above 0, and unmet demand is 0, Stockout is false. Overstock still cannot be evaluated, so the status is Not Assessable rather than Healthy / Normal.

Secondary indicators sit beside the main status and do not replace it: overdue/unconfirmed orders, potential shelf-life exposure, and data-quality warnings. If Stockout or Stockout Risk wins over Overstock, the overstock numbers can still be present, but the main status is the higher-priority one.

Comparisons use the unrounded results. Display formatting must not feed back into the comparison. Unavailable numbers are JSON `null`, never `0` and never `NaN`.

---

## G. FastAPI

CORS allows the local React origin. The frontend never receives the Gemini key.

| Method and path | Purpose |
|---|---|
| `GET /api/health` | Process is up, five datasets loaded, duplicate-removal count, conflict count, reconstructed-closing count |
| `GET /api/metadata` | Analysis date range, depots, SKUs, and the named thresholds |
| `GET /api/analysis?date=YYYY-MM-DD` | Full classification for that end-of-day date |
| `GET /api/summary?date=YYYY-MM-DD` | Backend runs the same analysis, then asks Gemini to explain it |

A missing or unparseable date, or a date outside 2026-06-01 through 2026-11-30, returns 400. The summary route does not accept a client-supplied result body, so the explanation cannot be based on altered numbers.

The JSON below is an illustrative schema only. Values are placeholders for types and nullability, not a calculated day. On every real date the five status counts sum to 160.

D01 and S001 identity values are real master data; all other values are placeholders.

```json
{
  "date": "YYYY-MM-DD",
  "status_counts": {
    "Stockout": 0,
    "Stockout Risk": 0,
    "Overstock": 0,
    "Healthy / Normal": 0,
    "Not Assessable": 160
  },
  "data_quality": {
    "exact_duplicate_rows_removed_total": 15,
    "exact_duplicate_rows_on_date": 0,
    "conflicting_keys": 0,
    "reconstructed_closing_rows_on_date": 0
  },
  "depots": [
    {
      "depot_id": "D01",
      "city": "Mumbai",
      "region": "West",
      "storage_capacity_units": 24000,
      "known_closing_stock": null,
      "reconstructed_sku_count": 0,
      "missing_sku_count": 20,
      "capacity_status": "incomplete",
      "capacity_utilisation_pct": null
    }
  ],
  "rows": [
    {
      "depot_id": "D01",
      "city": "Mumbai",
      "region": "West",
      "sku_id": "S001",
      "sku_name": "Wheat Flour 5kg",
      "category": "Staples",
      "shelf_life_days": 180,
      "main_status": "Not Assessable",
      "severity": null,
      "closing_stock": null,
      "closing_source": "missing_record",
      "units_demanded": null,
      "units_sold": null,
      "unmet_demand": null,
      "unmet_demand_rate_pct": null,
      "average_daily_demand": null,
      "demand_window_days": null,
      "demand_observation_count": null,
      "days_of_cover": null,
      "target_stock": null,
      "excess_stock": null,
      "cover_to_shelf_life_pct": null,
      "potential_shelf_life_exposure": false,
      "consecutive_days_out": null,
      "risk_horizon_days": 5,
      "projected_stockout_date": null,
      "projection": [],
      "planned_receipts": [],
      "overdue_orders": [],
      "reason": "Placeholder. Python writes the real reason.",
      "data_quality_warnings": ["missing_inventory_record"]
    }
  ]
}
```

A complete capacity object, when used for real, has a numeric `known_closing_stock`, `missing_sku_count` 0, `capacity_status` `complete`, and a numeric `capacity_utilisation_pct`. Reconstructed SKUs included in that total are reflected in `reconstructed_sku_count`.

Verified inputs only, not a classified result: on 2026-09-15, D05 / S006 has `closing_source` `reconstructed`, closing stock 295, `units_demanded` 19, `units_sold` 19, and unmet demand 0. Status, average daily demand, days of cover, and projection for that row are left to the engine.

`planned_receipts` lists every planned incoming order known on D, including expected dates beyond the horizon. Only dates inside the horizon are added in `projection`. `projected_stockout_date` is the first projected date on which the stockout-risk trigger is met, or null.

`GET /api/summary` returns:

```json
{
  "date": "2026-11-30",
  "ai_summary": null,
  "ai_status": "unavailable",
  "fallback_summary": "string",
  "model": null
}
```

`ai_status` is `ok` or `unavailable`. On failure, `ai_summary` is null. `fallback_summary` is populated on every response, including when `ai_status` is `ok`. The UI shows it only when `ai_status` is `unavailable`. This is the marked choice.

---

## H. React

One screen.

1. On load, call health and metadata. If the API is down, show that error and do not invent rows.
2. Date control limited to the metadata range. Default the control to 2026-11-30 so the required example is the first view.
3. Call `/api/analysis` for the selected date. Show loading and error states.
4. Status cards use `status_counts` from the response. The browser does not reclassify rows.
5. Depot capacity panel shows complete utilisation or an incomplete marker, plus the known subtotal and missing count.
6. Filters and sorting run in the browser on the returned rows: depot, category, main status, severity, shelf-life exposure, overdue order, and data-quality warning. Sort by status priority, severity, unmet demand, and days of cover.
7. The table shows depot, SKU, status, severity, closing stock with its source, unmet demand, days of cover, and the Python reason. A reconstructed closing stock is visibly marked and is not labeled as observed. `missing_record` is visibly marked as a missing inventory row.
8. Expanding a row shows demand window and observation count, projection by day, planned receipts, overdue labels, excess stock, shelf-life percentage, and warnings.
9. The summary panel calls `/api/summary`. It shows the Gemini text only when `ai_status` is `ok`. Otherwise it shows that the AI summary is unavailable and shows the Python fallback, labeled as rule-based. Showing that fallback text, rather than only the unavailable message, is the marked choice.

---

## I. Gemini

The backend client reads `GEMINI_API_KEY` and `GEMINI_MODEL` from the environment. The key is not put in the frontend, a response, or git. The model name stays configurable so a free-tier Google AI Studio model can be set in `.env`.

The prompt receives the date, status counts, depot-capacity notes, the data-quality summary, and rows that are not Healthy / Normal, with the Python fields already calculated. Send at most N rows, ordered Stockout (Critical first, then High), then Stockout Risk, then Overstock (High, Medium, Low), then Not Assessable. N is a constant in `config.py`. Include the count of omitted rows. Not Assessable rows are included in that cap so the payload cannot grow to all 160 combinations. The prompt does not receive the raw CSVs.

The instruction to the model is to explain those findings in plain English for a planner, using only the supplied numbers. It must not invent numbers, change a status or severity, treat a planned receipt as guaranteed, describe an overdue order as in transit, or use any fact not in the payload.

On timeout, error, or quota limit, the analysis page still works. The summary panel shows the unavailable message and the Python fallback. The fallback states the status counts and lists Stockout, then Stockout Risk, then Overstock, using the Python reason strings.

---

## J. Testing

Test the Python engine before React or Gemini. Use Pytest and FastAPI’s test client.

**Cleaning.** 15 exact duplicates removed; 0 conflicts; source CSV files are byte-identical before and after startup (compare checksums); 58 reconstructions match `opening + received − sold` and the next opening stock; D05/S006 on 15 September reconstructs to 295; blanks stay recorded as reconstructed; a fixture with a missing movement input does not reconstruct; a missing row is not filled with zero and uses `closing_source = missing_record`.

**Purchase orders.** Orders placed after D are excluded. Arrivals on or before D are not added again. Expected arrival after D with no known arrival is planned on the expected date. Expected arrival on or before D with no known arrival is overdue and absent from the projection. An actual date after D does not change the result. PO001946 follows the 20, 21, and 22 September treatments in section E, including that D07 has no inventory row on 21 or 22 September. Overdue labels match the 10 orders on 30 November.

**Demand and status.** Window choice, including the switch below 10 observations and rejection below 20. The 30-day fallback is tested with a synthetic fixture, because after 10 June the real primary window always has at least 10 observations. Boundary dates on the real file: 9 June has 9 observations and average daily demand is null; 10 June is the first date with 10 observations and uses the primary window. Missing days inside a window are omitted from the average, not zero-filled. Recorded zero demand is kept. Unmet demand and the divide-by-zero rate. Days of cover, target stock, and excess stock are null when average daily demand is 0. Projection adds a receipt on its expected date and does not apply future receipts early. Same-day arrived quantity is not added on top of closing stock. Cases: closing ≤ 0 with unmet demand 0 (High); closing ≤ 0 with unmet demand > 0 (Critical); closing > 0 with unmet demand > 0 (Critical); closing unavailable with unmet demand 0 (Stockout unknown, Not Assessable); closing above 0 with unmet demand null (Stockout unknown, Not Assessable); missing closing with and without reconstruction; insufficient history on 1 June; cover exactly 30 is not Overstock; cover exactly 45 is Low; cover exactly 60 is Medium; cover above 60 is High; shelf-life exposure only above 100% of stated shelf life; Stockout beats Stockout Risk beats Overstock. Average daily demand 0, closing stock above 0 and unmet demand 0 gives Not Assessable. Stockout unknown means Stockout Risk is not evaluated. Closing stock at or below 0 with unmet demand null gives High plus the warning. A synthetic conflicting-row fixture gives Not Assessable. An observed closing stock that violates the identity raises a data-quality warning.

**Counts.** On every date, status counts sum to 160. D07 on 21 and 22 September returns 20 Not Assessable rows each day. For D07, dates whose 14-day window contains both missing days and no other D07 gap use 12 observations. That is 23 September through 4 October. Later dates progressively exclude the missing days: 13 observations on 5 October and 14 from 6 October.

**Leakage.** For a date D, run against the full data and against data truncated to D. Inventory rows after D are removed in the truncated set; purchase orders are left in place so a wrong use of a future actual date will fail the comparison. The two results must match. The meaningful dates are 20 September (PO001946 still planned on its expected date), 21–23 September (that order’s status change and the D07 gap), and 15 September (reconstructed closing). Keep 30 November as a smoke test only: nothing in the files is dated after that day, so truncation changes nothing there. Also include 1 June for thin history.

**30 November 2026 acceptance checks before any interpretation of flags.** Raw inventory rows 161; unique depot–SKU keys 160; one exact duplicate, D06/S003; no blank closing stock; no missing combination; response contains 160 rows; duplicate count on that date is 1; purchase-order buckets are 2,257 arrived, 51 planned, 10 overdue with the labels above; status counts sum to 160. After the engine is correct, save the flags and the summary under `examples/` and review them by hand. Do not treat a hand-written flag count as the specification.

**API and UI.** 400 on a bad date. Nulls stay null. Health reports the load counts. React uses the returned status, shows reconstructed stock as reconstructed, sorts and filters, and still shows the table when the summary call fails.

---

## K. README and submission

The README needs to cover:

- How to start FastAPI and React, and that the CSVs are read from `data/` and not modified
- `GEMINI_API_KEY` and `GEMINI_MODEL` in `backend/.env`, with `.env.example` and no real key
- Definitions and formulas for Stockout, Stockout Risk, and Overstock, including why the windows and the 30-day and +2-day assumptions are initial planning choices
- Agent flow (data → Python engine → API → React, and API → Gemini → fallback)
- What Python decides and what Gemini only explains, including the fallback
- Data-quality findings and the handling in section C
- Assumptions and limitations from the decision reference: missing is not zero; planned is not guaranteed; no in-transit status; shelf-life ratio is not expiry; risk is a watch list; expected-arrival history cannot be reconstructed
- Future improvements (transfer optimisation and others)
- How to produce the 30 November example

Submission items from the assignment, with the decision reference applied:

- Repository or zip of the code
- README as above
- Saved flags and AI summary for 30 November 2026
- Optional 2–3 minute demo
- Live demo on 11 December 2026: the app, the definitions, what the data shows, and the limitations

---

## Phased build

Gating is as stated at the top.

**Phase 1 — Load and clean.** Completion: startup counts match section C, and the five files on disk are unchanged. Tests: duplicates, reconstruction, conflicts, missing rows.

**Phase 2 — Purchase orders and demand.** Completion: eligibility buckets on 30 November match section E, and window selection matches section D. Tests: the five purchase-order cases, PO001946, unmet demand, and early-date history.

**Phase 3 — Projection and classification.** Completion: every status uses the formulas and precedence in sections D and F, with nulls where a metric is unavailable. Tests: the status cases, receipt timing, and the leakage test on 1 June, 15 September, 20–23 September, and 30 November (smoke test only).

**Phase 4 — API.** Completion: the four endpoints return the structures in section G. Tests: bad dates, null handling, health counts.

**Phase 5 — React.** Completion: a user can select a date, read cards and the table, filter and sort, and see reconstructed stock and incomplete capacity. Check in the browser, including a failed summary call.

**Phase 6 — Gemini, fallback, and the 30 November artifact.** Completion: a successful summary quotes only supplied results; a forced failure leaves the table up and shows the fallback; `examples/` contains the flags and the summary. README matches section K.

**Phase 7 — Stretch, only after phase 6.** Transfer suggestions using distance, cost per unit, and transfer lead time. Not part of the approved core.

---

## Open points

These are not contradictions with the PDF. Points 1–3 change projection results. Point 4 does not change status. Point 5 confirms an added warning; the High label itself is the PDF rule.

1. **Forecast demand.** The projection formula subtracts `Forecast demand(t)`, and the only rate defined is average daily demand. The blueprint uses that same rate on every projected day. Confirm that a flat rate is what you want.
2. **When a same-day receipt prevents a risk flag.** End-of-day stock is `previous + receipts − demand`, and addition order does not change that end-of-day number. The reference also says to add the receipt after that day’s forecast demand, which only changes the outcome if the trigger is the balance after demand and before the receipt. Confirm which balance must reach `≤ 0`: end-of-day stock, or the post-demand pre-receipt balance.
3. **Horizon count.** The blueprint projects the next `lead time + 2` days and does not re-project D. Confirm that D+1 through D+(lead time + 2), inclusive, is the horizon.
4. **Consecutive days out.** Proposed rule: count calendar days backward from D while the stockout condition is true, using observed or reconstructed closing stock; stop on the first day that is not a stockout or that cannot be assessed. It would not affect status. Confirm or drop it.
5. **Warning on unconfirmed stockout.** High already applies when closing stock is at or below 0 and unmet demand is not confirmed, including when it is null. Confirm the added warning on that row. Do not treat the High label as undecided.

---

## Change log (cumulative)

- **M1.** Target and excess are null when average daily demand is null or 0, same as days of cover, with the PDF-formula note moved to the marked-choices list.
- **M2.** Stockout is false only when closing stock is known and above 0 and unmet demand is known and 0. Otherwise, if neither side is established, the status is Not Assessable.
- **M3.** The sample JSON is labeled as a schema. Its placeholders are Not Assessable, with null demand metrics and incomplete capacity, so they no longer contradict the rules. D05/S006 on 15 September is cited only for its verified reconstructed inputs.
- **M4.** The introduction no longer says the blueprint follows the PDF with nothing added. The ten silent choices are listed for approval.
- **M5.** The README list now names agent flow and future improvements.
- **M6.** Blueprint approval unlocks Phases 1–2 only. Open points 1–3 gate projection, point 4 gates consecutive days, and point 5 gates only the extra warning on unconfirmed stockouts; the High severity is already defined by the PDF.
- **M7.** The 21 September PO001946 bullet now says D07 has no rows that day, so the pair is Not Assessable anyway.
- **Wording.** “Rejected” is now “Excluded by the decision reference.” Average daily demand is spelled out at first use. The leakage test treats 30 November as a smoke test. Window tests add 9 June, 10 June, and a synthetic 30-day fallback. Cleaning checks CSV checksums. Tests also require status counts to sum to 160, 20 Not Assessable D07 rows on 21–22 September, and 12 D07 observations from 23 September through 4 October, 13 on 5 October, and 14 from 6 October. Gemini payloads are capped, with an omission count. The repeated architecture paragraph was removed. Missing rows use `closing_source = missing_record`. Open point 5 was reframed: High is the PDF rule, and only the added warning is left to confirm.
- **C1.** The top gating sentence says point 5 gates only the extra warning; High is already defined by the PDF. The phased-build section does not repeat that paragraph.
- **C2.** Section F lists three unknown-Stockout cases, including both inputs unavailable.
- **C3.** Stockout Risk is assessed only when Stockout is false. Unknown Stockout stays Not Assessable and Stockout Risk is not evaluated.
- **C4.** Three marked choices were added to the introduction: unknown Stockout, average daily demand of 0, and null target and excess when demand is 0. Section D states the zero-demand target and excess rule as a marked choice.
- **C5.** Phase 3 names the leakage dates 1 June, 15 September, 20–23 September, and 30 November as a smoke test only.
- **C6.** After the D07 gap, observations are 13 on 5 October and 14 from 6 October.
- **C7.** The schema note in G does not explain the edit. D01 and S001 are identified as real master data; other JSON values are placeholders.
- **C8.** This log includes the prior open-point-5 reframe and one entry for each C1–C11 correction.
- **C9.** The phased-build section says “Gating is as stated at the top.”
- **C10.** `fallback_summary` is populated on every summary response, including when `ai_status` is `ok`. The UI shows it only when `ai_status` is `unavailable`.
- **C11.** Gemini receives at most N rows, ordered Stockout (Critical first, then High), then Stockout Risk, then Overstock (High, Medium, Low), then Not Assessable. N lives in `config.py`, and the omitted count is included.

---

## R1–R10 checklist

- **R1.** The opening states that the decision reference is the source of truth, that silent points are marked choices, that this round’s corrections are at the end, and that no project files were modified.
- **R2.** The M4 log entry says “The ten silent choices”.
- **R3.** The `config.py` constants list includes N, with the value left for approval.
- **R4.** Section D states that null target and excess when demand is 0 is a marked choice, and that the PDF formula alone would set excess equal to closing stock.
- **R5.** The M1 log entry says the PDF-formula note was moved to the marked-choices list.
- **R6.** The heading is “Change log (cumulative)”. The two C1–C11 lists are one list.
- **R7.** The unknown-Stockout choice says the main status is Not Assessable and Stockout Risk is not evaluated.
- **R8.** Gemini row order is Stockout (Critical, then High), then Stockout Risk, then Overstock (High, Medium, Low), then Not Assessable.
- **R9.** Section J includes the five added cases: zero demand with stock above 0, unknown Stockout skipping risk, High plus warning when unmet demand is null, a conflicting-row fixture, and an identity-violation warning.
- **R10.** Gating requires approval of the classification choices (unknown Stockout, zero demand, null target and excess) before Phase 3.

All R1–R10 corrections have been applied. The blueprint is ready for final verification and approval.