# Implementation Log: Phase 3 (Projection and Classification)

**Project:** Inventory Rebalancing Agent (take-home assignment)
**Period covered:** from the Phase 3 planning request to the formal approval of Phase 3
**Log written:** 8 December 2026
**Earlier record:** `IMPLEMENTATION_LOG_PHASES_1_2.md` (inspection, Phase 1 and Phase 2)
**Purpose:** personal understanding, presentation preparation, and a record of how Phase 3 was built.

---

## How to read this document

The same conventions as the Phase 1–2 log are used:

- **Exact prompts** (your messages) are inside grey text boxes, copied word for word.
- **Exact responses** (my replies) are copied word for word between `BEGIN EXACT RESPONSE` and `END EXACT RESPONSE`.
  Their inner headings belong to the original reply.
- **Commands** are the real commands that were run, copied exactly, each with *What it does*, *Why*, and *Result*.
- Long outputs are shortened only where labelled **"Excerpt"**.
- Anything that is a summary and not an exact copy is labelled **"Summary"**.
- Where I made a mistake, this log says so and shows the correction.

**When a reply only displayed a file's contents**, the log shows my exact words around the code and marks the code itself as a Summary, because the full code is either reproduced once in Part 7 or is in the project folder. This avoids printing the same 100–370 lines several times.

### Extra glossary for Phase 3

(The Phase 1–2 log has the basic terms: CSV, pandas, DataFrame, venv, pytest, checksum, null, EOD, ADD, leakage.)

| Term | Simple meaning |
|---|---|
| **Projection** | A day-by-day estimate of future stock, starting from today's closing stock. |
| **Risk horizon** | How many future days the projection looks ahead: the depot's lead time + 2 days. |
| **Lead time** | How many days a new order usually takes to arrive at a depot (from `depots.csv`). |
| **Trigger** | The condition that turns a row into "Stockout Risk": projected stock before that day's receipt is 0 or below. |
| **Stock before receipt** | Yesterday's projected stock minus today's expected demand, before any expected order is added. |
| **Main status** | The single label each depot–SKU gets: Stockout, Stockout Risk, Overstock, Healthy / Normal, or Not Assessable. |
| **Severity** | How serious a Stockout or Overstock is (Critical/High, or Low/Medium/High). |
| **Precedence** | The order in which statuses win when more than one could apply: Stockout, then Stockout Risk, then Overstock, then Healthy / Normal. |
| **Boundary test** | A test that checks a value exactly at a limit (for example exactly 30 days of cover) to make sure the rule uses the right `>` or `≥`. |
| **Invariant** | A rule that must be true on every row and every date (for example "the projected stockout date is filled only on Stockout Risk rows"). |
| **Docstring** | The explanatory text at the top of a Python file or function, inside triple quotes. It does not change how the code runs. |

---

# Part 1: Phase 3 planning

## 1.1 The exact Phase 3 planning prompt

````text
We have completed and accepted Phase 1 and Phase 2. The implementation documentation for both phases is also completed.

I want to proceed with **Phase 3 planning only**.

Before preparing the plan, read and inspect:

1. `blueprint.md`
2. `Inventory_Rebalancing_Agent_Final_Decision_Reference.pdf`
3. `IMPLEMENTATION_LOG_PHASES_1_2.md`
4. The existing Phase 1 and Phase 2 backend code and tests.

The Final Decision Reference is the highest-priority source wherever it adds to or tightens the assignment. The approved blueprint and decisions recorded in the implementation documentation must also be followed.

### Phase 3 scope

Phase 3 is limited to:

1. Daily stock projection.
2. Incorporating eligible future planned PO receipts into the projection.
3. Stockout, Stockout Risk, Overstock and Not Assessable classifications.
4. Classification severity and status precedence.
5. Automated tests for Phase 3 calculations and classifications.

Do not implement consecutive-days-out logic, the additional unconfirmed-stockout warning, API, React, Gemini or any later-phase functionality.

### Important: unresolved decisions

The following three open points must be addressed before Phase 3 implementation:

1. **Demand forecast method:** The forecast method for projecting future demand. Evaluate the proposed flat Average Daily Demand (ADD) approach against the approved documents and explain the recommendation.

2. **Risk-trigger timing:** Clarify whether Stockout Risk should be triggered based on projected stock before an expected receipt arrives or on end-of-day projected stock after eligible receipts are included. Explain the consequences of each approach and recommend one.

3. **Projection horizon:** Clarify the inclusive projection horizon. The proposed approach is from D+1 through D+(replenishment lead time + 2), inclusive. Verify this against the assignment and explain the recommendation.

Do not treat these proposed approaches as approved decisions. Present the reasoning and ask for my approval.

Also identify the remaining classification choices that need approval, including:

- How Stockout should be handled when demand or required projection inputs are unknown.
- How zero ADD should affect Stockout Risk and Overstock classification.
- How null target stock or excess stock should affect Overstock classification.

For each choice, provide:
- The exact situation.
- The possible approaches.
- Your recommended approach.
- Why you recommend it.
- The effect on the final classification and user-facing result.

The previously approved decision that target stock and excess stock are null when ADD is zero must be preserved. Do not reopen or change it.

### Planning requirements

Prepare a detailed Phase 3 implementation plan covering:

1. The exact calculation and projection sequence.
2. The formulas for daily projected stock.
3. How planned PO receipts are included on their expected arrival dates.
4. How arrived and overdue/unconfirmed POs are handled.
5. How missing data, conflicting rows and unknown values are handled.
6. The classification rules and their precedence.
7. The severity rules, strictly following the approved reference.
8. The Python files to create or modify and the purpose of each.
9. The test files to create or modify and the test cases required.
10. Boundary-date tests and future-data leakage tests, including the previously identified 20–23 September dates.
11. How the existing 113 tests will be preserved and rerun.
12. Any dependencies between Phase 3 and later phases.

For every proposed calculation, explain the formula in simple language and give a small numerical example.

### Strict restrictions

- This is a planning and review task only.
- Do not create, edit, delete or modify any project files.
- Do not execute implementation commands.
- Do not modify the original CSV files.
- Do not change Phase 1 or Phase 2 business logic.
- Do not introduce extra features, unnecessary code or additional dependencies.
- Do not implement anything from Phase 4 onwards.
- Do not make business-rule decisions on my behalf.
- If the assignment, reference and blueprint do not clearly settle something, identify it and ask me rather than guessing.

At the end, provide:
- A complete Phase 3 implementation plan.
- A separate list of all decisions requiring my approval.
- Any conflicts or ambiguities found in the existing documents or code.
- Confirmation that no project files were modified.

**Stop after presenting the plan. Wait for my review and explicit approval before implementing Phase 3.**
````

**What it asked:** a plan only. Settle three open points (forecast method, trigger timing, horizon) by asking, not deciding, and list every other choice that needs approval.

## 1.2 Command used during planning (read-only)

My message before the command (exact): "Before planning I'm doing a read-only check: confirming the documents and code are unchanged since Phase 2, and measuring how often the open-decision situations actually occur in the real data. Python runs with `-B` so it writes no cache files."

```bash
cd /Users/tanmayireddy/Desktop/Inventory_Rebalancing_Task && ls -l blueprint.md Inventory_Rebalancing_Agent_Final_Decision_Reference.pdf IMPLEMENTATION_LOG_PHASES_1_2.md backend/app/*.py backend/tests/*.py && shasum -a 256 data/*.csv | diff - /private/tmp/claude-501/s/313885477307/scratchpad/csv_checksums_before.txt && echo "CSV checksums identical"; cd backend && .venv/bin/python -B -c "
import pandas as pd
from app.data_loader import load_and_clean
from app import demand
c=load_and_clean()
tot=dict(pairdays=0,add_null=0,add_zero=0,closing_null=0,unmet_null=0,stock_true=0,stock_unknown=0,stockfalse_addnull=0,stockfalse_addzero=0)
days_addnull=set()
for D in pd.date_range('2026-06-01','2026-11-30'):
    m=demand.demand_metrics_for_date(c.inventory,c.skus,D,c.depot_ids,c.sku_ids)
    cl=m.closing_stock; u=m.unmet_demand; a=m.average_daily_demand
    st=((cl<=0).fillna(False))|((u>0).fillna(False))
    sf=((cl>0).fillna(False))&((u==0).fillna(False))
    unk=~st&~sf
    tot['pairdays']+=len(m); tot['add_null']+=int(a.isna().sum()); tot['add_zero']+=int((a==0).fillna(False).sum())
    tot['closing_null']+=int(cl.isna().sum()); tot['unmet_null']+=int(u.isna().sum())
    tot['stock_true']+=int(st.sum()); tot['stock_unknown']+=int(unk.sum())
    tot['stockfalse_addnull']+=int((sf&a.isna()).sum()); tot['stockfalse_addzero']+=int((sf&(a==0).fillna(False)).sum())
    if a.isna().any(): days_addnull.add(D.date().isoformat())
print(tot); print('dates with any null ADD:',sorted(days_addnull))
print(c.depots[['depot_id','replenishment_lead_time_days']].to_dict('records'))
"
```

| Part | What it does (simple) |
|---|---|
| `ls -l ...` | Shows sizes and dates of the documents and code, to confirm nothing changed since Phase 2. |
| `shasum ... \| diff ...` | Confirms the CSVs still match the original fingerprints. |
| `python -B -c "..."` | Runs the existing Phase 2 code on all 183 dates and counts how often each open-decision situation happens. `-B` stops Python writing cache files. |

- *Why:* so each decision could be explained with its real effect on this data, not only in theory.
- *Result (exact output, first part shortened):*

```text
(Excerpt: file listing showing no code or test file newer than 19:21, and the documents unchanged)
CSV checksums identical
{'pairdays': 29280, 'add_null': 1440, 'add_zero': 0, 'closing_null': 40, 'unmet_null': 40, 'stock_true': 66, 'stock_unknown': 40, 'stockfalse_addnull': 1440, 'stockfalse_addzero': 0}
dates with any null ADD: ['2026-06-01', '2026-06-02', '2026-06-03', '2026-06-04', '2026-06-05', '2026-06-06', '2026-06-07', '2026-06-08', '2026-06-09']
[{'depot_id': 'D01', 'replenishment_lead_time_days': 3}, {'depot_id': 'D02', 'replenishment_lead_time_days': 2}, {'depot_id': 'D03', 'replenishment_lead_time_days': 3}, {'depot_id': 'D04', 'replenishment_lead_time_days': 4}, {'depot_id': 'D05', 'replenishment_lead_time_days': 3}, {'depot_id': 'D06', 'replenishment_lead_time_days': 3}, {'depot_id': 'D07', 'replenishment_lead_time_days': 4}, {'depot_id': 'D08', 'replenishment_lead_time_days': 4}]
```

**What this told us (simple):**
- ADD is never exactly 0 in this data, so the zero-ADD rules matter only for correctness, not for real results.
- ADD is unknown only on 1–9 June (all 160 pairs, 1,440 pair-days).
- "Stockout unknown" happens only for the 40 missing D07 rows on 21–22 September.

## 1.3 My complete Phase 3 plan

`BEGIN EXACT RESPONSE`

# Phase 3 plan: projection and classification

**This is a plan only. I haven't created, edited or deleted any file.**

## 0. What I checked first

**Sources re-read**
- `blueprint.md`, the Decision Reference and `IMPLEMENTATION_LOG_PHASES_1_2.md`.
- The Phase 1–2 code and tests.

**File state, all read-only**
- The blueprint and the Decision Reference have the same size and timestamps as before.
- No code or test file has changed since Phase 2 (latest timestamp 19:21).
- The CSV checksums still match the originals.

**One read-only measurement.** I ran the existing Phase 2 code over all 183 dates. Python ran with `-B`, so no files were written. The results show how often each open decision actually applies in this data:

| Situation (depot–SKU–days) | Count | When |
|---|---|---|
| Total | 29,280 | 183 days × 160 |
| ADD unknown | 1,440 | Only 1–9 June, all 160 pairs |
| ADD exactly 0 | **0** | Never |
| Stockout unknown | 40 | Only D07 on 21–22 Sep (missing rows) |
| Stockout established | 66 | Across all dates |
| No stockout and ADD unknown | 1,440 | Same as row 2 |

**What this means**
- The zero-ADD choices don't change any real result. They only matter for correctness and for tests.
- The unknown-input choices affect exactly two groups: **all 160 pairs on 1–9 June** and **D07 on 21–22 Sep**.

---

## 1. Calculation sequence for one date D

1. **Demand and stock numbers.** `demand_metrics_for_date(D)` from Phase 2 gives closing stock, its source, unmet demand, ADD, days of cover, target, excess and the shelf-life percentage.
2. **Orders.** `classify_orders(D)` and then `planned_receipts_by_date` from Phase 2 give the planned receipts by expected date. Arrived and overdue orders are never receipts.
3. **Horizon.** Each depot gets a horizon in days (decision **D3**).
4. **Projection.** Each pair gets a day-by-day projection when its closing stock and ADD are both known (decisions **D1, D2, D4, D11**).
5. **Stockout.** Each pair's stockout state is true, false or unknown.
6. **Status.** The main status follows the precedence rules.
7. **Severity.** Severity follows the main status.
8. **Counts.** Status counts must add up to 160.

## 2. Projection formulas, with examples

**Risk horizon** = depot lead time + 2.
- In simple words: how many days ahead to look. A new order takes about the lead time to arrive, and the 2 extra days are the agreed buffer.
- Example: Pune (D02) has a lead time of 2, so the horizon is 4 days. Indore (D07) has a lead time of 4, so it is 6 days.

**Forecast demand(t)** = ADD on every future day (decision **D1**).
- Example: 420 units demanded over 14 valid days gives ADD = 30, so each projected day uses 30.

**Projected stock**, starting from P(D) = closing stock on D:
- `stock before receipt(t) = P(t−1) − forecast demand(t)`
- `P(t) = stock before receipt(t) + planned receipts(t)`
- In simple words: each day, take away that day's expected demand. Then add any order expected to arrive that day.

The Decision Reference says the receipt is added "after that day's forecast demand", which is why the steps are written in that order. The end-of-day figure is exactly the Decision Reference formula.

**Worked example**
- Closing stock 50, ADD 30, horizon 4.
- One planned order of 100 units is expected on D+2.

| Day | Before receipt | Receipt | End of day |
|---|---|---|---|
| D+1 | 50 − 30 = **20** | 0 | 20 |
| D+2 | 20 − 30 = **−10** | 100 | 90 |
| D+3 | 90 − 30 = 60 | 0 | 60 |
| D+4 | 60 − 30 = 30 | 0 | 30 |

**How orders are treated in the projection**
- **Planned:** added only on its expected date, and only if that date is inside the horizon. Orders expected later stay in the planned-receipts list but are not added.
- **Arrived:** never added, because it is already inside closing stock.
- **Overdue or unconfirmed:** never added.
- **Placed after D:** invisible on D.
- **Arrival dates after D:** blanked by the Phase 2 code before anything else runs.

**Rounding:** all values are kept unrounded.

## 3. Missing, conflicting and unknown data

| Situation | Effect |
|---|---|
| No inventory row on D (`missing_record`) | Closing stock and unmet demand are unknown, so Stockout is unknown and the status is **Not Assessable** (decision **D5**). |
| Conflicting rows on D (`has_conflict`) | **Not Assessable** (decision **D9**). Never summed or picked. |
| Closing stock rebuilt (`reconstructed`) | Used normally as the starting stock. Its source label stays visible. |
| ADD unknown (not enough history) | No projection and no cover. If Stockout is false, the status is **Not Assessable** (decision **D6**). |
| ADD = 0 | The projection is flat and cover is unknown. If Stockout is false, the status is **Not Assessable** (decision **D7**). |
| Any unknown value | Stays null. It is never treated as 0 and never shown as NaN. |

## 4. Classification rules, in this order

1. **Conflict on D:** Not Assessable.
2. **Stockout state**
   - **True** when closing stock is known and ≤ 0, **or** unmet demand is known and > 0.
   - **False** only when closing stock is known and > 0, **and** unmet demand is known and = 0.
   - **Unknown** otherwise.
3. **Stockout true:** main status **Stockout**.
4. **Stockout unknown:** **Not Assessable**, and Stockout Risk is not evaluated.
5. **Stockout false and ADD unknown:** **Not Assessable**.
6. **Stockout false and ADD known:** run the projection. If the trigger is met on any day in the horizon (decision **D2**), the status is **Stockout Risk**. The first such day is `projected_stockout_date`.
7. **Overstock check**, decided **only** by days of cover (decision **D8**):
   - Days of cover unknown (ADD = 0): **Not Assessable** (decision **D7**).
   - Days of cover > 30: **Overstock**.
8. **Otherwise:** **Healthy / Normal**.

**Examples**

| Closing stock | Unmet demand | Main status |
|---|---|---|
| 120 | 15 | Stockout. Positive stock doesn't cancel unmet demand. |
| 0 | 0 | Stockout |
| unknown | 15 | Stockout. The unmet-demand signal is enough. |
| 200 | unknown | Not Assessable |

**Precedence:** Stockout, then Stockout Risk, then Overstock, then Healthy / Normal. Not Assessable is used when the information is insufficient.

Stockout Risk and Overstock can't both be true. Cover above 30 days with flat demand can't reach 0 within at most 6 days, and planned receipts only add stock.

## 5. Severity rules (strictly from the Decision Reference)

**Stockout**

| Severity | Condition | Example |
|---|---|---|
| Critical | Unmet demand known and > 0 | Closing 0, unmet 50 |
| High | Closing ≤ 0 and no confirmed unmet demand (0 or unknown) | Closing 0, unmet 0 |

- When both conditions are true, severity is Critical.
- There is no 20% rate cutoff.
- The extra warning when unmet demand is unknown (open point 5) is left out, as you instructed.

**Overstock**, using unrounded days of cover:

| Severity | Days of cover | Example values |
|---|---|---|
| Low | Above 30 and up to 45 | 30.01 and 45 are Low. 30 is not Overstock. |
| Medium | Above 45 and up to 60 | 45.5 and 60 are Medium. |
| High | Above 60 | 61 is High. |

**Stockout Risk, Healthy / Normal and Not Assessable:** severity is null (decision **D10**).

## 6. Files

**New**

| File | Purpose |
|---|---|
| `backend/app/projection.py` | `risk_horizon_days()` and `project_stock()`. Returns the daily rows (date, forecast demand, receipts, stock before receipt, end-of-day stock) and the first trigger date. |
| `backend/app/classification.py` | `stockout_state()`, `stockout_severity()`, `overstock_severity()`, `classify_pair()`, `classify_date(D)` for all 160 pairs, and `status_counts()`. |
| `backend/tests/test_projection.py` | Projection tests. |
| `backend/tests/test_classification.py` | Status and severity tests. |
| `backend/tests/test_phase3_leakage.py` | Leakage tests. |

**Changed, by adding only:** `backend/app/config.py` gets `RISK_BUFFER_DAYS = 2`, the overstock severity limits 45 and 60, and the status and severity names.

**Not touched:** `data_loader.py`, `cleaning.py`, `demand.py`, `purchase_orders.py` and all existing tests. No new libraries are needed.

## 7. Tests

**Projection (`test_projection.py`)**
- **Horizon:** 4 for D02, 5 for D01/D03/D05/D06, 6 for D04/D07/D08.
  - The projection covers D+1 through D+horizon, and D itself is not projected again.
- **Demand:** the same ADD is subtracted every day.
- **Receipts:**
  - Added on the expected date and never earlier.
  - A receipt on the last horizon day is counted. One on the day after is not.
  - Several orders on the same date are added together.
  - Overdue and arrived orders are never added.
- **Trigger boundary:**
  - A projection that reaches exactly 0 triggers.
  - One that stays at +0.01 does not.
- **Trigger timing (D2):** in the example from section 2, the dip happens on the receipt day. The result depends on the chosen option.
- **ADD = 0:** the projection is flat and never triggers when stock is above 0.
- **Unknown inputs:** with closing stock or ADD unknown, the projection is empty and the trigger date is null.
- **Negative stock (D4):** a value below 0 is carried forward exactly as the formula gives.

**Classification (`test_classification.py`)**
- **Made-up cases:**

| Situation | Expected |
|---|---|
| Closing ≤ 0, unmet = 0 | Stockout High |
| Closing ≤ 0, unmet > 0 | Stockout Critical |
| Closing > 0, unmet > 0 | Stockout Critical |
| Closing unknown, unmet > 0 | Stockout Critical |
| Closing ≤ 0, unmet unknown | Stockout High |
| Closing unknown, unmet = 0 | Not Assessable, risk not evaluated |
| Closing > 0, unmet unknown | Not Assessable, risk not evaluated |
| Both unknown | Not Assessable, risk not evaluated |
| Missing row | Not Assessable |
| Conflict | Not Assessable |
| Stockout false, ADD unknown | Not Assessable |
| Stockout false, ADD = 0 | Not Assessable |
| Rebuilt closing ≤ 0 | Stockout, with source `reconstructed` |
| Days of cover 30 / 30.01 / 45 / 45.5 / 60 / 61 | Not Overstock / Low / Low / Medium / Medium / High |

- **Precedence:**
  - Stockout beats Stockout Risk.
  - Stockout beats Overstock (unmet demand > 0 with high cover).
  - Stockout Risk beats Overstock.
- **Overstock and shelf life:**
  - An Overstock row has null target and excess only when its inputs are unknown.
  - Shelf-life exposure is true only above 100%.
- **Real data, expected results that follow directly from the rules:**

| Date | Expected |
|---|---|
| Every date | Status counts add up to 160 |
| 1–9 June | All 160 Not Assessable. No stockouts exist on those days and ADD is unknown. |
| 10 June | First date where every pair gets a full classification |
| 15 Sep | D05/S006 starts from 295 (rebuilt) and is Healthy / Normal. Cover is 14.2, and 295 − 5 × 20.71 > 0 even before receipts. |
| 21 and 22 Sep | 20 D07 pairs are Not Assessable each day |
| 23 Sep | D07 pairs are classified using 12 observations |
| 30 Nov | D01/S004, D01/S009, D02/S020 and D03/S017 are Stockout Critical. The other 156 are left to the engine and checked by hand afterwards, not hard-coded. |

**Leakage (`test_phase3_leakage.py`)**
- **Dates:** 1 June, 15 Sep, 20, 21, 22 and 23 Sep, and 30 Nov (30 Nov as a smoke test only).
- **(a) Blueprint version:** results from the full data equal results with inventory after D removed and the order file kept whole.
- **(b) Approved stronger version:** the same comparison, with the order file also cut to "as known on D".
- **Extra checks:**
  - On 20 Sep, D07/S014's projection adds 220 units (PO001946) on 21 Sep, and does not use the actual arrival of 22 Sep.
  - On 21 Sep, PO001946 is overdue and not in any projection.
  - On 22 Sep, D07 is Not Assessable, and the arrived quantity is not turned into stock.
  - The CSV checksums are unchanged.

**Keeping the existing 113 tests passing**
- No Phase 1–2 logic changes, and `config.py` only gets new lines.
- I'll run the full suite (113 + new) with `pytest -v`, then again with `-W error` so any warning counts as a failure, and then check the checksums.

## 8. Links to later phases (none of this is built now)
- **Phase 4 (API):** turns `classify_date` output into the JSON from section G of the blueprint (nulls, never NaN), adds `status_counts`, and checks the date (a bad date returns error 400).
- **Phase 6 (Gemini and fallback):** sorts rows by severity: Critical, High, Stockout Risk, Overstock High → Low, then Not Assessable. It also needs the value N.
- **Open points 4 and 5** (consecutive days out, the extra warning) stay null or absent until you decide them.

---

## Decisions that need your approval

| # | Decision | Options | Recommendation and reason | Effect on results |
|---|---|---|---|---|
| **D1** | Forecast method (open point 1) | (a) ADD on every future day. (b) Day-of-week or trend forecasting. | **(a).** ADD is the only demand rate the documents define. The Decision Reference also rules out advanced forecasting for this scope. (b) would be a new business rule. | The projection falls in a straight line, apart from receipts. |
| **D2** | When the risk trigger is checked (open point 2) | (A) End-of-day stock after receipts. (B) Stock after that day's demand and before the receipt. | **(B).** The Decision Reference says the receipt is added "after that day's forecast demand". Under (A) that sentence would make no difference. Planned receipts are also "not guaranteed", and (B) is the more careful choice. | In the section 2 example, (B) flags **Stockout Risk on D+2**. (A) shows nothing, so the pair could be Healthy. (B) flags more pairs, specifically those that run out on the day an order is due. |
| **D3** | Horizon (open point 3) | (a) D+1 to D+(lead time + 2), inclusive. (b) D to D+(lead time + 1). | **(a).** D's stock is already known at end of day, so D isn't a forecast. "Lead time + 2 days" then means that many future days. | D02 looks at 4 future days and D07 at 6. On 30 Nov all planned receipts (1–4 Dec) fall inside every horizon. |
| **D4** | Negative projected stock | (a) Carry it forward exactly as the formula gives. (b) Set it to 0 (lost sales aren't backordered). | **(a).** It is the Decision Reference formula and adds no new rule. | It only changes the numbers shown after the first trigger day. The status and trigger date are the same either way. |
| **D5** | Stockout unknown (marked choice) | (a) Not Assessable, risk not evaluated. (b) Treat as no stockout and continue. | **(a).** The Decision Reference says to use Not Assessable when information is insufficient. (b) could wrongly show Healthy. | D07 on 21–22 Sep gives 20 Not Assessable rows each day. |
| **D6** | No stockout but ADD unknown | (a) Not Assessable. (b) Healthy / Normal. | **(a).** Neither risk nor overstock can be checked. | **All 160 pairs on 1–9 June are Not Assessable.** This is worth mentioning in the README and the presentation. |
| **D7** | ADD = 0, stock above 0, unmet 0 (marked choice) | (a) Not Assessable. (b) Healthy / Normal. (c) Overstock. | **(a).** Cover can't be calculated, and the Decision Reference says not to treat it as unlimited. (b) hides possible excess and (c) invents a value. Risk is calculated and comes out false, but overstock can't be checked. | Not Assessable, with null cover, target and excess. This happens **0 times** in the real data. |
| **D8** | Null target or excess and Overstock | (a) Overstock decided only by days of cover. Target and excess are supporting numbers. (b) Also require target and excess. | **(a).** The Decision Reference defines Overstock as cover > 30 only. Target and excess are null exactly when cover is null, so (b) would change nothing. The approved null-at-ADD-0 rule stays as it is. | No extra effect. Every Overstock row will have numeric target and excess. |
| **D9** | Conflicting rows on D (marked choice) | (a) Always Not Assessable. (b) Stockout if **every** conflicting row shows a stockout signal. | **(a).** The blueprint says "do not sum and do not pick one". It is also simpler to explain. | No effect on the real data, which has no conflicts. |
| **D10** | Severity for Stockout Risk, Healthy / Normal and Not Assessable (marked choice) | (a) Null. (b) Invent a scale. | **(a).** No scale was approved for these. | The severity column is empty for those statuses. |
| **D11** | When projection is shown | (a) Whenever closing stock and ADD are known, for any status, including Stockout rows ("projected stock where calculable", Decision Reference §10). (b) Only when Stockout Risk is evaluated. | **(a).** It follows the Decision Reference wording, and Stockout still wins by precedence. | Stockout rows also show a projection and a trigger date. This is display only. |
| **D12** | Phase boundary | Do the reason text, depot capacity, per-row warnings and the `analysis.py` assembly belong in Phase 3 or Phase 4? | **Phase 4.** They aren't in your Phase 3 scope list, and classification doesn't need them. | Phase 3 output is status, severity and projection data, not yet the final JSON. |

## Conflicts and unclear points found
1. **Order of demand and receipt (D2):** the Decision Reference's end-of-day formula and its "after demand" sentence only differ if the trigger is checked before the receipt. This is the open point.
2. **Negative stock in the projection (D4):** neither document says whether a negative projection should be stopped at 0.
3. **Contents of each projected day:** the blueprint's `projection: []` doesn't list what each day contains. If D2 is (B), each day needs a "stock before receipt" value. The plan includes it.
4. **Shelf-life percentage display:** the Decision Reference says to show it "on every Overstock row". Phase 2 calculates it for every row. I recommend keeping the data as it is and having the Phase 5 screen show it on Overstock rows. This is display only.
5. **Consecutive days out:** the Decision Reference asks for it "where available", but it is excluded from Phase 3. The field stays null, and the README will need to explain why.
6. **Conflict source label:** a pair with conflicting rows has an empty `closing_source` in the Phase 2 code (noted in the Phase 2 report). Phase 3 will use `has_conflict` instead, so there is no code change.
7. **No conflict between documents and code:** the blueprint, the Decision Reference and the Phase 1–2 code agree everywhere else. The approved rule that target and excess are null when ADD is 0 is kept as it is.

## Files modified
None. My only actions were listing files, checking checksums and one read-only Python run with `-B`, which wrote no cache files. The CSV checksums still match the originals.

Please approve or change D1–D12. I won't start Phase 3 until you do.

`END EXACT RESPONSE`

**Note added in this log:** the D11 row above says Stockout rows would show "a projection and a trigger date". You questioned the "trigger date" part in your next message, and it was changed (see Part 2). The final rule is that the projected stockout date is **null** on Stockout rows.

---

# Part 2: Decisions and the D11 clarification

## 2.1 The exact decisions prompt

````text
I have reviewed the Phase 3 plan.

My decisions are:

- D1: Approve A.
- D2: Approve B.
- D3: Approve A.
- D4: Approve A.
- D5: Approve A.
- D6: Approve A.
- D7: Approve A.
- D8: Approve A.
- D9: Approve A.
- D10: Approve A.
- D12: Approve Phase 4 as the boundary.

For D11, I approve generating the projection whenever closing stock and ADD are known, including for rows already classified as Stockout.

However, clarify the meaning of `projected_stockout_date`.

If a row is already in Stockout on the selected date D, it should not be described as first becoming a Stockout on D+1 simply because the projected stock remains negative.

My recommendation is:
- Generate the projection normally.
- Preserve the Stockout classification.
- Keep `projected_stockout_date` null for a row already classified as Stockout on D.
- For other applicable rows, record the first future date on which the pre-receipt projected stock reaches or falls below zero.

Please verify this interpretation against the Decision Reference and explain whether it is consistent. If the reference requires something different, show me the exact conflict before proceeding.

Also strengthen the Phase 3 test plan with the following boundary tests:
1. Days of cover exactly 30 and just above 30.
2. Overstock with a maximum six-day projection horizon.
3. Positive closing stock with unmet demand greater than zero and cover above 30.
4. An existing Stockout whose projected stock remains negative.
5. A Stockout Risk trigger occurring exactly on a planned receipt date, checked before that receipt is added.

Do not modify any project files or start implementation.

Update the Phase 3 plan only where necessary and explain the final interpretation of D11.

Wait for my final approval before implementing Phase 3.
````

**Why this step mattered:** my plan would have given a Stockout row a "projected stockout date" of D+1 just because its already-negative stock stays negative. That would wrongly suggest the stockout *starts* tomorrow. You caught this before any code was written.

## 2.2 My complete D11 clarification response

`BEGIN EXACT RESPONSE`

# Phase 3 plan update: what `projected_stockout_date` means (D11) and five added boundary tests

I didn't modify any files and haven't started implementing.

## 1. Your recommendation for D11, checked against the Decision Reference

**Your recommendation:**
- Build the projection normally.
- Keep the Stockout status.
- Leave `projected_stockout_date` null for rows already in Stockout on D.
- For other applicable rows, record the first future day whose before-receipt stock is ≤ 0.

**This is consistent with the Decision Reference and the blueprint. Nothing conflicts.**

| Source | What it says | Fits your recommendation? |
|---|---|---|
| Decision Reference §5 | "Flag Stockout Risk when projected stock reaches zero or below within the risk horizon, **unless a higher-priority Stockout condition applies**." | Yes. For a row already in Stockout, the risk trigger doesn't apply, so there is no projected stockout to date. |
| Decision Reference §5 | "Keep observed closing stock, projected future stock … separate." | Yes. The projection rows are still shown; only the date field is left out. |
| Decision Reference §10 | The output should include "projected stock, **projected stockout date where calculable**". | Yes, see the note below. |
| Blueprint G | "`projected_stockout_date` is the first projected date on which the **stockout-risk trigger** is met, or null." | Yes. The date is tied to the Stockout Risk check, not to the projection itself. |
| Blueprint F | "Assess Stockout Risk only when Stockout is false." | Yes. |

**Note on "where calculable":** the Decision Reference never defines this field more precisely than that phrase. Someone could read it as "fill the date whenever a projection exists." But the phrase only lists the field as one to include where calculable; it doesn't require a date on every row with a projection. Also, the blueprint defines the date in terms of the Stockout Risk check, and the Decision Reference says the check doesn't apply when Stockout applies. So leaving the date null for a Stockout row doesn't break the Decision Reference, and no information is lost because the projection is still shown.

### Final meaning of D11

| Field | Rule |
|---|---|
| `projection` | Filled whenever closing stock and ADD are both known, for **any** status, including Stockout. |
| `projected_stockout_date` | Filled **only when Stockout Risk is checked**, meaning Stockout is false and ADD is known. It is the first day from D+1 to D+horizon whose before-receipt stock is ≤ 0. In every other case it is null. |

**Simple rule:** `projected_stockout_date` has a value **if and only if** the main status is **Stockout Risk**. The tests will check this on every row, every date.

| Row on D | Projection | `projected_stockout_date` |
|---|---|---|
| Stockout (any severity), closing stock and ADD known | Shown, and may stay negative | **null** |
| Stockout with closing stock unknown (from unmet demand only) | Empty (no starting stock) | null |
| Stockout false, ADD known, trigger met | Shown | **First day the trigger is met** (status Stockout Risk) |
| Stockout false, ADD known, trigger not met | Shown | null |
| Stockout false, ADD = 0 (Not Assessable, D7) | Shown, flat | null |
| Stockout false, ADD unknown (Not Assessable, D6) | Empty | null |
| Stockout unknown: closing stock > 0, unmet demand unknown, ADD known (D5) | Shown, because both inputs are known (D11) | **null**, because the risk check is skipped (D5) |
| Conflict or missing row | Empty | null |

The second-to-last case wasn't covered explicitly before. It follows directly from D5 and D11 together and doesn't occur in the real data.

## 2. Plan changes (only where needed)

**Section 4, step 6, new wording.** When Stockout is false and ADD is known:
1. Run the projection.
2. If any day from D+1 to D+horizon has before-receipt stock ≤ 0, the status is **Stockout Risk**, and `projected_stockout_date` is the first such day.
3. Otherwise `projected_stockout_date` stays null.

For every other row, `projected_stockout_date` is null even when a projection is shown.

**Section 6:** `classify_pair()` sets `projected_stockout_date` only in step 6 above. `project_stock()` will still report the first day it went ≤ 0 as its own result. Classification decides whether that becomes `projected_stockout_date`.

**Section 7, additions to `test_classification.py`** (all made-up data):

| # | Test | Input | Expected |
|---|---|---|---|
| 1a | Cover exactly 30 | Closing 600, ADD 20, unmet 0, horizon 6, no receipts | Cover 30.0, **not Overstock**. Day-6 stock is 480, so no risk. **Healthy / Normal**, severity null, date null. |
| 1b | Cover just above 30 | Closing 601, ADD 20 (cover 30.05) | **Overstock Low** |
| 2 | Overstock with the longest horizon (6 days, e.g. D07) | Closing 620, ADD 20 (cover 31), no receipts | Six days of projection, all positive; day 6 before-receipt stock is 500. **Overstock Low**, date null, risk not triggered. |
| 3 | Positive stock with unmet demand and high cover | Closing 800, ADD 20 (cover 40), demand 30, sold 20 (unmet 10) | **Stockout Critical**. Cover 40, target 600 and excess 200 are still reported. Date null. The Overstock numbers stay visible, but Stockout wins. |
| 4a | Existing Stockout with a falling projection | Closing 0, unmet 10, ADD 20, horizon 5 | Projection before receipts: −20, −40, −60, −80, −100. **Stockout Critical**. Date **null**, not D+1. |
| 4b | Same, without unmet demand | Closing 0, unmet 0, ADD 20 | **Stockout High**, projection negative, date null |
| 5a | Trigger on a receipt day, checked before the receipt | Closing 50, ADD 30, 100 units on D+2, horizon 4 | D+2 before receipt is **−10** (end of day 90). **Stockout Risk**, date **D+2**. Shows rule B is used. |
| 5b | Exactly 0 on a receipt day | Closing 60, ADD 30, 100 units on D+2 | D+2 before receipt is **0**. Triggers because the rule is ≤ 0. Date D+2. |
| 5c | Receipt arrives one day before the dip | Closing 50, ADD 30, 100 units on D+1 | Before-receipt stock 20, 90, 60, 30. **No trigger**. Healthy / Normal (cover 1.67), date null. |

**Rule-wide check on the real data, every date:** `projected_stockout_date` has a value **only** on Stockout Risk rows, and **every** Stockout Risk row has one.

**Everything else in the plan stays the same.**

## 3. Your decisions, as I'll implement them

| # | Decision |
|---|---|
| D1 | Flat ADD on every future day |
| D2 | Trigger on before-receipt stock: previous day's stock − demand ≤ 0 |
| D3 | Horizon D+1 to D+(lead time + 2), inclusive |
| D4 | Negative projected stock is carried forward as is |
| D5 | Stockout unknown → Not Assessable, risk not checked |
| D6 | No stockout and ADD unknown → Not Assessable |
| D7 | ADD = 0 with stock > 0 and unmet 0 → Not Assessable |
| D8 | Overstock decided only by days of cover |
| D9 | Conflict on D → Not Assessable |
| D10 | Severity null for Stockout Risk, Healthy / Normal and Not Assessable |
| D11 | Projection whenever closing stock and ADD are known. `projected_stockout_date` only on Stockout Risk rows (section 1). |
| D12 | Reason text, depot capacity, warnings and `analysis.py` belong to Phase 4 |

I'm waiting for your final approval before implementing Phase 3.

`END EXACT RESPONSE`

## 2.3 The approved decisions D1–D12 in simple words

| # | Decision | What it means for a beginner |
|---|---|---|
| D1 | Flat ADD forecast | Every future day is assumed to have the same demand: the recent daily average. |
| D2 | Check before the receipt | If stock would run out during a day before an expected delivery arrives, that counts as a risk, even if the delivery refills it by evening. |
| D3 | Horizon D+1 to D+(lead time + 2) | Look forward from tomorrow for "lead time + 2" days. Today is already known, so it is not re-projected. |
| D4 | No floor at 0 | Negative projected numbers are kept as calculated. They only affect numbers shown after the first risk day. |
| D5 | Unknown stockout → Not Assessable | If we cannot tell whether the product is out of stock, we do not guess. |
| D6 | Unknown ADD → Not Assessable | Without enough demand history we cannot project or measure cover. |
| D7 | ADD = 0 → Not Assessable | Days of cover cannot be divided by 0, so overstock cannot be judged. |
| D8 | Overstock uses only days of cover | Target and excess stock are supporting numbers only. |
| D9 | Conflict → Not Assessable | Disagreeing rows are never added up or picked. |
| D10 | Severity only for Stockout and Overstock | Other statuses have an empty severity. |
| D11 | Projection shown when possible; date only for Stockout Risk | A product already out of stock is not described as "running out tomorrow". |
| D12 | Phase boundary | Reason text, depot capacity, warnings and `analysis.py` are Phase 4 work. |

The earlier Phase 2 rule that **target and excess stock are null when ADD is 0** was kept and not reopened.

---

# Part 3: Implementation approval

## 3.1 The exact implementation approval prompt

````text
I have reviewed the updated Phase 3 plan, including the D11 clarification and the additional boundary tests.

I approve all decisions D1–D12 exactly as documented in the updated plan.

I specifically approve the clarified D11 interpretation:

- Generate projections whenever closing stock and ADD are known, including for existing Stockout rows.
- Preserve the existing Stockout classification.
- Keep `projected_stockout_date` null for rows already classified as Stockout.
- Populate `projected_stockout_date` only for Stockout Risk rows, using the first future date on which before-receipt projected stock reaches or falls below zero.

I also approve all the additional boundary tests listed in the updated plan.

### Implementation approval

You may now proceed with **Phase 3 implementation only**.

Important instructions:

1. Follow the approved blueprint, Final Decision Reference and updated Phase 3 plan.
2. Implement only projection and classification functionality.
3. Preserve all approved Phase 1 and Phase 2 business logic.
4. Do not modify the original CSV files.
5. Keep the code simple, readable and limited to what the approved requirements need.
6. Reuse existing functions and calculations. Do not introduce duplicate or unnecessary code.
7. Do not add unapproved features, dependencies or complexity.
8. Do not implement any Phase 4 or later functionality.
9. Create the planned automated tests, including all approved boundary and leakage tests.
10. Run the complete existing and new test suite. Run it again with warnings treated as errors.
11. Verify that the original CSV checksums remain unchanged.

After implementation, provide a detailed report containing:
- Every file created or modified and its purpose.
- The implementation steps and commands actually executed.
- The formulas and rules implemented, explained in simple language.
- The test results, including the number of tests passed and any warnings or failures.
- The actual results from the real datasets for relevant dates.
- Confirmation that no original CSV files were modified.
- Any implementation choices or deviations, if any.

Do not begin Phase 4.

**Stop after Phase 3 is complete and wait for my review and explicit approval before proceeding.**
````

## 3.2 Why the plan was reviewed twice before coding

1. **The three open points changed results.** D2 alone decides whether a product that runs out on a delivery day is flagged. Settling it before coding avoided rewriting code and tests.
2. **The review found a real wording problem (D11).** Without it, Stockout rows would have shown a misleading "projected stockout date".
3. **Boundary tests were agreed first.** The five extra tests you added became a fixed contract the code had to meet.
4. **Scope stayed controlled.** D12 kept reason text, capacity and the API out of Phase 3.

---

# Part 4: Phase 3 implementation

## 4.1 Commands and actions (in order)

**Step I-1: add constants and write the two modules** (file tools, not shell)

My message before this step (exact): "Implementing Phase 3. First the new constants in `config.py`, added at the end only."

- Edited `backend/app/config.py`: new lines added at the end only (see section 4.2).
- Wrote `backend/app/projection.py` and `backend/app/classification.py` (full code in Part 7).

**Step I-2: quick real-data check (smoke test)**

My message before this step (exact): "Both modules are written. Before writing tests I'm running a quick check on the real data, timing all 183 dates."

```bash
cd /Users/tanmayireddy/Desktop/Inventory_Rebalancing_Task/backend && .venv/bin/python -B -c "
import time, pandas as pd
from app.data_loader import load_and_clean
from app import classification as cl
c=load_and_clean()
t=time.time(); tot={}; risk_ok=True; na=0
for D in pd.date_range('2026-06-01','2026-11-30'):
    r=cl.classify_date(c.inventory,c.purchase_orders,c.depots,c.skus,D,c.depot_ids,c.sku_ids)
    s=cl.status_counts(r); assert sum(s.values())==160
    for k,v in s.items(): tot[k]=tot.get(k,0)+v
    risk_ok &= ((r.main_status=='Stockout Risk')==r.projected_stockout_date.notna()).all()
print('seconds',round(time.time()-t,1)); print(tot, 'risk/date invariant', risk_ok)
for D in ['2026-06-01','2026-06-10','2026-09-15','2026-09-20','2026-09-21','2026-09-23','2026-11-30']:
    r=cl.classify_date(c.inventory,c.purchase_orders,c.depots,c.skus,D,c.depot_ids,c.sku_ids)
    print(D, cl.status_counts(r), r[r.main_status!='Healthy / Normal'].severity.value_counts(dropna=False).to_dict())
"
```

- *What it does:* classifies all 160 pairs on every one of the 183 dates, checks the counts add up to 160, checks the D11 rule (date only on Stockout Risk rows), and prints a summary for 7 key dates.
- *Why:* to catch obvious mistakes before writing the formal tests.
- *Result (exact output):*

```text
seconds 2.1
{'Stockout': 66, 'Stockout Risk': 907, 'Overstock': 266, 'Healthy / Normal': 26561, 'Not Assessable': 1480} risk/date invariant True
2026-06-01 {'Stockout': 0, 'Stockout Risk': 0, 'Overstock': 0, 'Healthy / Normal': 0, 'Not Assessable': 160} {<NA>: 160}
2026-06-10 {'Stockout': 0, 'Stockout Risk': 9, 'Overstock': 0, 'Healthy / Normal': 151, 'Not Assessable': 0} {<NA>: 9}
2026-09-15 {'Stockout': 0, 'Stockout Risk': 5, 'Overstock': 2, 'Healthy / Normal': 153, 'Not Assessable': 0} {<NA>: 5, 'Low': 1, 'High': 1}
2026-09-20 {'Stockout': 0, 'Stockout Risk': 3, 'Overstock': 1, 'Healthy / Normal': 156, 'Not Assessable': 0} {<NA>: 3, 'High': 1}
2026-09-21 {'Stockout': 0, 'Stockout Risk': 3, 'Overstock': 1, 'Healthy / Normal': 136, 'Not Assessable': 20} {<NA>: 23, 'High': 1}
2026-09-23 {'Stockout': 0, 'Stockout Risk': 6, 'Overstock': 1, 'Healthy / Normal': 153, 'Not Assessable': 0} {<NA>: 6, 'Medium': 1}
2026-11-30 {'Stockout': 4, 'Stockout Risk': 7, 'Overstock': 4, 'Healthy / Normal': 145, 'Not Assessable': 0} {<NA>: 7, 'Critical': 4, 'Low': 3, 'High': 1}
```

(The variable `na=0` in the script was never used. It is harmless.)

**Step I-3: write the three test files** (file tools)

My message before this step (exact, two parts):
"The real data looks right:
- Status counts add up to 160 on every date.
- Not Assessable totals 1,480 (1,440 on 1–9 June plus 40 for D07).
- `projected_stockout_date` has a value exactly on the Stockout Risk rows.
- All 183 dates run in 2.1 seconds.

Now writing the three Phase 3 test files."

Files written: `backend/tests/test_projection.py`, `backend/tests/test_classification.py`, `backend/tests/test_phase3_leakage.py`.

**Step I-4: run the full test suite**

```bash
cd /Users/tanmayireddy/Desktop/Inventory_Rebalancing_Task/backend && .venv/bin/python -m pytest -q 2>&1 | tail -30
```

- *What it does:* runs every test (Phases 1–3) quietly.
- *Result (exact):*

```text
........................................................................ [ 36%]
........................................................................ [ 72%]
.......................................................                  [100%]
199 passed in 3.32s
```

**Step I-5: strict run, count per file, warnings check, CSV fingerprints**

My message before this step (exact): "All 199 pass. Now the strict run with warnings treated as errors, the count per file, and the checksum check."

```bash
cd /Users/tanmayireddy/Desktop/Inventory_Rebalancing_Task/backend && .venv/bin/python -m pytest -q -W error 2>&1 | tail -2; .venv/bin/python -m pytest -v 2>&1 | grep -E "PASSED|FAILED|ERROR" | sed -E 's/::.*(PASSED|FAILED|ERROR).*/ \1/' | sort | uniq -c; .venv/bin/python -m pytest -q 2>&1 | grep -ci warn; cd .. && shasum -a 256 data/*.csv | diff - /private/tmp/claude-501/s/313885477307/scratchpad/csv_checksums_before.txt && echo "CSV checksums identical"; ls -l data | tail -5
```

| Part | What it does (simple) |
|---|---|
| `pytest -q -W error` | Runs all tests and treats any warning as a failure. |
| `pytest -v ... uniq -c` | Counts passed tests per file. |
| `grep -ci warn` | Counts lines mentioning a warning. `0` means none. |
| `shasum ... diff` | Compares CSV fingerprints with the saved originals. |
| `ls -l data` | Shows CSV sizes and dates. |

- *Result (exact):*

```text
.......................................................                  [100%]
199 passed in 3.32s
  51 tests/test_classification.py PASSED
  20 tests/test_cleaning.py PASSED
  15 tests/test_data_loader.py PASSED
  37 tests/test_demand.py PASSED
  17 tests/test_phase2_leakage.py PASSED
  18 tests/test_phase3_leakage.py PASSED
  17 tests/test_projection.py PASSED
  23 tests/test_purchase_orders.py PASSED
   1 tests/test_source_files_unchanged.py PASSED
0
CSV checksums identical
-rw-rw-r--@ 1 tanmayireddy  staff  1067586  5 Dec 15:43 daily_inventory.csv
-rw-rw-r--@ 1 tanmayireddy  staff     1220  5 Dec 15:43 depot_transfers.csv
-rw-rw-r--@ 1 tanmayireddy  staff      281  5 Dec 15:43 depots.csv
-rw-rw-r--@ 1 tanmayireddy  staff   129136  5 Dec 15:43 purchase_orders.csv
-rw-rw-r--@ 1 tanmayireddy  staff      919  5 Dec 15:43 skus.csv
```

**Step I-6: collect real-data details for the report**

My message before this step (exact): "Last step: collecting the 30 November details and the 20 September PO001946 projection for the report (read-only)."

```bash
cd /Users/tanmayireddy/Desktop/Inventory_Rebalancing_Task/backend && .venv/bin/python -B -c "
import pandas as pd
from app.data_loader import load_and_clean
from app import classification as cl
c=load_and_clean()
f=lambda D: cl.classify_date(c.inventory,c.purchase_orders,c.depots,c.skus,D,c.depot_ids,c.sku_ids)
r=f('2026-11-30')
x=r[r.main_status!='Healthy / Normal']
print(x[['main_status','severity','closing_stock','unmet_demand','average_daily_demand','days_of_cover','risk_horizon_days','projected_stockout_date']].sort_values('main_status').round(2).to_string())
p=f('2026-09-20').loc[('D07','S014')]
print('20 Sep D07/S014', p.main_status, p.closing_stock, round(p.average_daily_demand,2)); print(pd.DataFrame(p.projection).round(2).to_string())
"
```

- *Result (exact):*

```text
<string>:9: UserWarning: obj.round has no effect with datetime, timedelta, or period dtypes. Use obj.dt.round(...) instead.
<string>:11: UserWarning: obj.round has no effect with datetime, timedelta, or period dtypes. Use obj.dt.round(...) instead.
                   main_status  severity  closing_stock  unmet_demand  average_daily_demand  days_of_cover  risk_horizon_days projected_stockout_date
depot_id sku_id                                                                                                                                      
D02      S017        Overstock       Low            500             0                 12.21          40.94                  4                     NaT
D03      S018        Overstock       Low            161             0                   4.5          35.78                  5                     NaT
D05      S013        Overstock      High            945             0                 13.43          70.37                  5                     NaT
D06      S016        Overstock       Low             99             0                  3.29          30.13                  5                     NaT
D01      S004         Stockout  Critical              0            50                 88.93            0.0                  5                     NaT
         S009         Stockout  Critical              0            52                 67.14            0.0                  5                     NaT
D02      S020         Stockout  Critical              0            33                 32.07            0.0                  4                     NaT
D03      S017         Stockout  Critical              0             6                 19.36            0.0                  5                     NaT
D01      S005    Stockout Risk      <NA>            263             0                 72.93           3.61                  5              2026-12-04
         S012    Stockout Risk      <NA>             99             0                 44.14           2.24                  5              2026-12-03
D04      S013    Stockout Risk      <NA>             52             0                 12.07           4.31                  6              2026-12-05
D05      S009    Stockout Risk      <NA>            160             0                 47.14           3.39                  5              2026-12-04
D06      S005    Stockout Risk      <NA>            130             0                 50.21           2.59                  5              2026-12-03
         S013    Stockout Risk      <NA>             43             0                  9.36            4.6                  5              2026-12-05
D08      S014    Stockout Risk      <NA>             59             0                 25.29           2.33                  6              2026-12-03
20 Sep D07/S014 Healthy / Normal 56 21.0
        date  forecast_demand  planned_receipts  stock_before_receipt  projected_eod_stock
0 2026-09-21             21.0               220                  35.0                255.0
1 2026-09-22             21.0                 0                 234.0                234.0
2 2026-09-23             21.0                 0                 213.0                213.0
3 2026-09-24             21.0                 0                 192.0                192.0
4 2026-09-25             21.0                 0                 171.0                171.0
5 2026-09-26             21.0                 0                 150.0                150.0
```

- The two `UserWarning` lines came from the `.round()` call **in this one-off query**, not from the app. The strict test run in Step I-5 showed the app produces no warnings.

**Step I-7: update my memory note (outside the project)**

- Edited `/Users/tanmayireddy/.claude/projects/-Users-tanmayireddy-Desktop-Inventory-Rebalancing-Task/memory/phase-gated-workflow.md` to record the Phase 3 status.
- This is not part of the project and does not affect the application.

## 4.2 Files created or modified in Phase 3

| File | Change | Purpose (simple) |
|---|---|---|
| `backend/app/projection.py` | **New** | Works out the horizon and the day-by-day projected stock for one depot–SKU. |
| `backend/app/classification.py` | **New** | Gives each depot–SKU its main status, severity and projected stockout date; runs this for all 160 pairs on a date; counts statuses. |
| `backend/tests/test_projection.py` | **New** (17 tests) | Tests the projection rules. |
| `backend/tests/test_classification.py` | **New** (51 tests) | Tests statuses, severities, precedence, the 5 approved boundary tests, and real-data results. |
| `backend/tests/test_phase3_leakage.py` | **New** (18 tests) | Tests that future data does not change past classifications. |
| `backend/app/config.py` | **Added to only**, then a docstring update (Part 6) | New constants: `RISK_BUFFER_DAYS = 2`, `OVERSTOCK_LOW_MAX_DAYS = 45`, `OVERSTOCK_MEDIUM_MAX_DAYS = 60`, the five status names, `ALL_STATUSES`, and the four severity names. |

**Not changed:** `data_loader.py`, `cleaning.py`, `demand.py`, `purchase_orders.py`, `conftest.py` and all Phase 1–2 test files. No new libraries.

**Lines added to `config.py` (exact):**

```python
# ---------------------------------------------------------------------------
# Phase 3: projection and classification (blueprint F, decision reference 5, 7, 8)
# ---------------------------------------------------------------------------
# Risk horizon = depot replenishment lead time + this buffer (initial assumption).
RISK_BUFFER_DAYS = 2

# Overstock severity by days of cover: Low > 30 and <= 45, Medium > 45 and <= 60, High > 60.
OVERSTOCK_LOW_MAX_DAYS = 45
OVERSTOCK_MEDIUM_MAX_DAYS = 60

# Main statuses, in precedence order, then Not Assessable.
STATUS_STOCKOUT = "Stockout"
STATUS_RISK = "Stockout Risk"
STATUS_OVERSTOCK = "Overstock"
STATUS_HEALTHY = "Healthy / Normal"
STATUS_NOT_ASSESSABLE = "Not Assessable"
ALL_STATUSES = [
    STATUS_STOCKOUT,
    STATUS_RISK,
    STATUS_OVERSTOCK,
    STATUS_HEALTHY,
    STATUS_NOT_ASSESSABLE,
]

SEVERITY_CRITICAL = "Critical"
SEVERITY_HIGH = "High"
SEVERITY_MEDIUM = "Medium"
SEVERITY_LOW = "Low"
```

## 4.3 How it works, in simple words

### Projection (`projection.py`)

| Item | Rule | Example |
|---|---|---|
| Horizon | lead time + 2 | D02: 2 + 2 = 4 days. D07: 4 + 2 = 6 days. |
| Days projected | D+1 to D+horizon. D is not projected again. | On 30 Nov with horizon 5: 1–5 Dec. |
| Forecast demand | ADD every day | ADD 30 → 30 each day |
| Stock before receipt | yesterday's stock − ADD | 50 − 30 = 20 |
| End-of-day stock | stock before receipt + planned receipts that day | −10 + 100 = 90 |
| Trigger | first day with stock before receipt ≤ 0 | D+2 in the example below |
| Negative values | kept as calculated (no floor) | −10 stays −10 |
| No projection | closing stock or ADD unknown → empty | |

**Worked example:** closing 50, ADD 30, 100 units expected on D+2:

| Day | Before receipt | Receipt | End of day |
|---|---|---|---|
| D+1 | 20 | 0 | 20 |
| D+2 | **−10** | 100 | 90 |

The trigger fires on D+2 even though end-of-day stock is 90, because demand happens before the delivery (D2).

### Classification (`classification.py`)

| Order | Condition | Main status | Severity | `projected_stockout_date` |
|---|---|---|---|---|
| 1 | Conflicting rows on D (D9) | Not Assessable | null | null |
| 2 | Closing stock ≤ 0, or unmet demand > 0 | Stockout | Critical if unmet > 0, otherwise High | null |
| 3 | Not enough information to know about a stockout (D5) | Not Assessable | null | null |
| 4 | No stockout, but ADD unknown (D6) | Not Assessable | null | null |
| 5 | Stock before receipt ≤ 0 on any day in the horizon (D2) | Stockout Risk | null (D10) | first such day (D11) |
| 6 | ADD = 0, so days of cover unknown (D7) | Not Assessable | null | null |
| 7 | Days of cover > 30, unrounded (D8) | Overstock | Low (≤ 45), Medium (≤ 60), High (> 60) | null |
| 8 | Otherwise | Healthy / Normal | null | null |

**Why this order:** it follows the approved precedence. Stockout is checked before Stockout Risk, which is checked before Overstock. Not Assessable is returned as soon as information is missing for the next check.

**How the pieces connect (`classify_date`)**
1. Get the Phase 2 numbers for all 160 pairs (`demand_metrics_for_date`).
2. Sort the purchase orders as known on D (`classify_orders`) and total the planned quantities per expected date (`planned_receipts_by_date`).
3. For each pair: work out the horizon, run the projection, then classify.
4. Add five columns: `risk_horizon_days`, `projection`, `projected_stockout_date`, `main_status`, `severity`.

Nothing from Phase 2 is calculated again; it is reused.

## 4.4 My complete Phase 3 report

`BEGIN EXACT RESPONSE`

# Phase 3 report: projection and classification

Phase 3 is finished. **All 199 tests pass**: the 113 from Phases 1–2 and 86 new ones. They also pass with warnings treated as errors. The five original CSVs are unchanged. I haven't started Phase 4.

## 1. Files created and modified

| File | Change | What it does |
|---|---|---|
| `backend/app/projection.py` | **New** | `risk_horizon_days()` (lead time + 2) and `project_stock()`. It returns one entry per projected day (date, forecast demand, planned receipts, stock before receipt, end-of-day stock) and the first day the stock before the receipt is ≤ 0. |
| `backend/app/classification.py` | **New** | The status and severity rules for one pair. `classify_date()` runs them for all 160 pairs on a date, and `status_counts()` counts the results. |
| `backend/tests/test_projection.py` | **New**, 17 tests | Horizon, flat demand, receipt timing, the trigger rule, negative values, unknown inputs. |
| `backend/tests/test_classification.py` | **New**, 51 tests | Stockout, Not Assessable and overstock cases, the five boundary tests you approved, precedence, one full run on made-up data, and checks on the real data. |
| `backend/tests/test_phase3_leakage.py` | **New**, 18 tests | Both leakage comparisons, the PO001946 checks on 20–22 Sep, and the CSV checksums. |
| `backend/app/config.py` | **Added to only** | `RISK_BUFFER_DAYS = 2`, the overstock limits 45 and 60, the five status names and the four severity names. |

**Not changed:** `data_loader.py`, `cleaning.py`, `demand.py`, `purchase_orders.py`, and every Phase 1–2 test file. No new libraries.

**Reuse:** `classify_date` gets its numbers from the Phase 2 functions `demand_metrics_for_date`, `classify_orders` and `planned_receipts_by_date`. Nothing is calculated twice.

## 2. Steps and commands actually run
1. Added the Phase 3 constants to the end of `config.py`, then wrote `projection.py` and `classification.py`.
2. **Quick check on the real data** (`python -B`, so no cache files): ran all 183 dates in 2.1 seconds.
   - Status counts added up to 160 on every date.
   - `projected_stockout_date` had a value exactly on the Stockout Risk rows.
3. Wrote the three test files.
4. **Full test run:** `cd backend && .venv/bin/python -m pytest -q` gave **199 passed in 3.32s**.
5. **Strict run, plus counts per file and the checksum check:**
   - `.venv/bin/python -m pytest -q -W error` gave **199 passed**.
   - Counting with `pytest -v | grep | sort | uniq -c` gave the table in section 4.
   - `grep -ci warn` found 0 warnings.
   - Comparing `shasum -a 256 data/*.csv` against the saved originals printed "CSV checksums identical".
6. **Read-only query (`python -B`)** to collect the 30 Nov and 20 Sep details below.
   - It printed two pandas `UserWarning`s caused by a `.round()` call in my query itself, not by the app. The strict test run shows the app produces no warnings.
7. Updated my memory note (outside the project) to record that Phase 3 is done and waiting for review.

## 3. Rules implemented
**Projection, for each pair on date D**
- **Horizon:** the depot's lead time + 2. That gives 4 days for D02, 5 for D01, D03, D05 and D06, and 6 for D04, D07 and D08. It runs from D+1 to D+horizon, and D itself is not projected again (D3).
- **Each day:**
  - Stock before receipt = yesterday's end-of-day stock − ADD (D1).
  - End-of-day stock = stock before receipt + planned receipts expected that day.
- **When it's made:** only when closing stock and ADD are both known. In that case it is made for every status, including Stockout (D11).
- **Negative values:** carried forward as calculated (D4).
- **Orders:** only planned orders are added, and only on their expected date. Arrived and overdue orders are never added.

**Status checks, in order**

| Order | Condition | Main status | Severity | `projected_stockout_date` |
|---|---|---|---|---|
| 1 | Conflicting rows on D (D9) | Not Assessable | null | null |
| 2 | Closing stock ≤ 0, or unmet demand > 0 | Stockout | Critical if unmet > 0, otherwise High | null |
| 3 | Not enough information to know about a stockout (D5) | Not Assessable | null | null |
| 4 | No stockout, but ADD unknown (D6) | Not Assessable | null | null |
| 5 | Stock before receipt ≤ 0 on any day in the horizon (D2) | Stockout Risk | null (D10) | first such day (D11) |
| 6 | ADD = 0, so days of cover unknown (D7) | Not Assessable | null | null |
| 7 | Days of cover > 30, unrounded (D8) | Overstock | Low (≤ 45), Medium (≤ 60), High (> 60) | null |
| 8 | Otherwise | Healthy / Normal | null | null |

**Example:** closing stock 50, ADD 30, 100 units expected on D+2.
- Stock before receipt: 20 on D+1, −10 on D+2.
- End-of-day stock on D+2 is 90, but the check uses the −10.
- Result: Stockout Risk, with `projected_stockout_date` = D+2.

## 4. Test results

| File | Phase | Passed |
|---|---|---|
| `test_data_loader.py` | 1 | 15 |
| `test_cleaning.py` | 1 | 20 |
| `test_source_files_unchanged.py` | 1 | 1 |
| `test_demand.py` | 2 | 37 |
| `test_purchase_orders.py` | 2 | 23 |
| `test_phase2_leakage.py` | 2 | 17 |
| `test_projection.py` | 3 | 17 |
| `test_classification.py` | 3 | 51 |
| `test_phase3_leakage.py` | 3 | 18 |
| **Total** | | **199 passed, 0 failed, 0 warnings** |

**Your five added boundary tests all pass:**

| # | Case | Result |
|---|---|---|
| 1 | Days of cover exactly 30 | Healthy / Normal |
| 1 | Days of cover 30.05 | Overstock Low |
| 2 | Cover 31 with a 6-day horizon | Overstock Low; day 6 stock is still 500 |
| 3 | Closing 800, unmet 10, cover 40 | Stockout Critical; target 600 and excess 200 still reported |
| 4 | Stockout with a projection of −20 to −100 | Status kept, date null |
| 5 | Stock before receipt −10 on the receipt day | Stockout Risk, date D+2 |
| 5 | Exactly 0 before the receipt | Triggers |
| 5 | Receipt arrives one day earlier | No trigger |

## 5. Results on the real data

**All 183 dates added together (29,280 pair-days)**

| Status | Count |
|---|---|
| Stockout | 66 |
| Stockout Risk | 907 |
| Overstock | 266 |
| Healthy / Normal | 26,561 |
| Not Assessable | 1,480 |

- **Not Assessable** happens only on 1–9 June (all 160 pairs each day, 1,440 in total) and for D07 on 21–22 Sep (20 each day, 40 in total).
- **The date field** has a value on every Stockout Risk row and on no other row, on every date.

**Selected dates**

| Date | Stockout | Risk | Overstock | Healthy | Not Assessable |
|---|---|---|---|---|---|
| 1 Jun | 0 | 0 | 0 | 0 | 160 |
| 10 Jun | 0 | 9 | 0 | 151 | 0 |
| 15 Sep | 0 | 5 | 2 | 153 | 0 |
| 20 Sep | 0 | 3 | 1 | 156 | 0 |
| 21 Sep | 0 | 3 | 1 | 136 | 20 (D07) |
| 23 Sep | 0 | 6 | 1 | 153 | 0 |
| **30 Nov** | **4** | **7** | **4** | **145** | **0** |

**Specific pairs**
- **15 Sep, D05/S006:** starts from the rebuilt 295, projects 5 days, and is **Healthy / Normal**.
- **20 Sep, D07/S014:** closing stock 56, ADD 21.
  - The projection adds 220 units (PO001946) on **21 Sep**, its expected date, and nothing on 22 Sep, its actual arrival date.
  - Stock before the receipt on 21 Sep is 35, so the result is Healthy / Normal.
- **21–22 Sep, D07/S014:** Not Assessable with no projection (no inventory row). PO001946 is overdue on 21 Sep.

**30 November: the 15 pairs that aren't Healthy**

| Status | Pairs |
|---|---|
| Stockout Critical | D01/S004 (unmet 50), D01/S009 (52), D02/S020 (33), D03/S017 (6) |
| Stockout Risk | D01/S005 (3 Dec... see below), D01/S012, D04/S013, D05/S009, D06/S005, D06/S013, D08/S014 |
| Overstock | D05/S013 **High** (70.4 days), D02/S017 Low (40.9), D03/S018 Low (35.8), D06/S016 Low (30.1) |

Stockout Risk dates on 30 Nov:
- **3 Dec:** D01/S012, D06/S005, D08/S014.
- **4 Dec:** D01/S005, D05/S009.
- **5 Dec:** D04/S013, D06/S013.

**For the presentation:**
- Each of the 7 Stockout Risk pairs has an overdue order (one of the 10 listed in Phase 2), and the projection leaves those orders out on purpose.
- Three of the four Stockouts (D01/S004, D01/S009 and D02/S020) also have orders more than 2 days late.

## 6. Original CSVs
The checksums match the saved originals, and the file dates are unchanged (5 Dec 15:43). The Phase 3 leakage test file also includes its own checksum test.

## 7. Choices made while coding, and deviations
- **Deviations from D1–D12, the blueprint or the Decision Reference:** none.
- **Choices with no effect on results:**
  - `classify_date` takes its inputs (inventory, orders, depots, SKUs) as separate arguments. This lets the leakage tests pass in cut-off data.
  - The projection is stored as a list of daily entries in a `projection` column.
  - Turning this output into JSON, including empty-value handling, is left to Phase 4 (D12).
- **One test is artificial:** `test_stockout_risk_beats_overstock_inputs` passes in a trigger date by hand. With flat demand, Stockout Risk and Overstock can't both occur naturally, so this only proves the order of the checks.
- **Not done, as instructed:** consecutive days out, the extra warning on unconfirmed stockouts, reason text, depot capacity, warning lists, `analysis.py`, API, React and Gemini.

I'm waiting for your review and approval before Phase 4.

`END EXACT RESPONSE`

**Correction to this report (see Part 5.3):** in the 30 November table, the Stockout Risk row contains a leftover note, "D01/S005 (3 Dec... see below)". It should read just "D01/S005". Its correct projected stockout date is **4 December**, as the date list below the table already shows.

---

# Part 5: Code review, corrections and clarifications

After the report, you reviewed the code file by file. Three small corrections came out of this review. None changed any business rule or test result.

## 5.1 Display of `backend/app/projection.py`

### Exact prompt

````text
Please display the complete current contents of:

`backend/app/projection.py`

Important:
- Do not modify or create any files.
- Do not run formatting or refactoring.
- Do not make any code changes.
- Display the entire file, from the first line to the last line.
- Do not shorten the output or replace sections with summaries.
````

### Action and response

- Action: read the file with the file-reading tool (no shell command, no change).
- My exact opening sentence: "Here is `backend/app/projection.py` in full, lines 1–71. I didn't modify anything."
- **Summary:** the reply then showed all 71 lines. The full code is reproduced once in Part 7.1. The file has not changed since.

## 5.2 Display of `backend/app/classification.py` and the typo found

### Exact prompt

````text
Please display the complete current contents of:

backend/app/classification.py

Important:
- Do not modify or create any files.
- Do not run formatting or refactoring.
- Do not make any code changes.
- Display the entire file, from the first line to the last line.
- Do not shorten the output or replace sections with summaries.
````

### Action and response

- Action: read the file (no change).
- My exact opening sentence: "Here is `backend/app/classification.py` in full, lines 1–166. I didn't modify anything."
- **Summary:** the reply showed all 166 lines (reproduced once in Part 7.2; unchanged since).
- My exact closing note:

`BEGIN EXACT RESPONSE`

One correction to my Phase 3 report: in the 30 November table, the Stockout Risk row has a leftover note reading "D01/S005 (3 Dec... see below)". It should just say D01/S005. Its correct date, 4 Dec, is in the list of dates under that table.

`END EXACT RESPONSE`

## 5.3 Correction of the Phase 3 report table

### Exact prompt

````text
In the Phase 3 implementation report, correct the 30 November Stockout Risk table:

- Change `D01/S005 (3 Dec... see below)` to `D01/S005`.
- Keep its correct projected stockout date as 4 December in the date list below.

This is a documentation-only correction. Do not modify any application code, tests, or business logic. Report the change made.
````

### My complete response

`BEGIN EXACT RESPONSE`

I've made the correction. The Phase 3 report exists only as a chat message, not as a project file, so this updated section replaces the old one and no file was changed.

**Corrected section 5 of the Phase 3 report: the 15 pairs that aren't Healthy on 30 November**

| Status | Pairs |
|---|---|
| Stockout Critical | D01/S004 (unmet 50), D01/S009 (52), D02/S020 (33), D03/S017 (6) |
| Stockout Risk | D01/S005, D01/S012, D04/S013, D05/S009, D06/S005, D06/S013, D08/S014 |
| Overstock | D05/S013 **High** (70.4 days), D02/S017 Low (40.9), D03/S018 Low (35.8), D06/S016 Low (30.1) |

Stockout Risk dates on 30 Nov (unchanged):
- **3 Dec:** D01/S012, D06/S005, D08/S014.
- **4 Dec:** D01/S005, D05/S009.
- **5 Dec:** D04/S013, D06/S013.

**What changed:** in the Stockout Risk row, "D01/S005 (3 Dec... see below)" now reads "D01/S005". The date list below it already gave D01/S005 the correct date, 4 December, and is unchanged. The rest of the report is unchanged.

I'll use this corrected version when we write the Phase 3 log. I'm waiting for your review and approval of Phase 3.

`END EXACT RESPONSE`

## 5.4 Display of `backend/app/purchase_orders.py`

### Exact prompt

````text
Please display the complete current contents of:

backend/app/purchase_orders.py

Important:
- Do not modify or create any files.
- Do not run formatting or refactoring.
- Do not make any code changes.
- Display the entire file, from the first line to the last line.
    •        •    Do not shorten the output or replace sections with summaries.
````

### Action and response

- Action: read the file (no change).
- My exact opening sentence: "Here is `backend/app/purchase_orders.py` in full, lines 1–128. I didn't modify anything."
- **Summary:** the reply showed all 128 lines. This is a Phase 2 file, unchanged in Phase 3; Phase 3 only calls its functions `classify_orders` and `planned_receipts_by_date`.

## 5.5 Display of `backend/app/config.py` and the outdated docstring

### Exact prompt

````text
Please display the complete current contents of:

backend/app/config.py

Important:
- Do not modify or create any files.
- Do not run formatting or refactoring.
- Do not make any code changes.
- Display the entire file, from the first line to the last line.
    •        •    Do not shorten the output or replace sections with summaries.
````

### Action and response

- Action: read the file (no change).
- My exact opening sentence: "Here is `backend/app/config.py` in full, lines 1–136. I didn't modify anything."
- **Summary:** the reply showed all 136 lines (the version before the docstring update).
- My exact closing note:

`BEGIN EXACT RESPONSE`

The comment at the top of the file still says "Phase 1 only needs…", which is out of date now that the file also holds the Phase 2 and Phase 3 settings. It doesn't affect how the code runs. If you'd like it updated, approve it and I'll fix it as a separate small change.

`END EXACT RESPONSE`

## 5.6 Correction: `config.py` docstring

### Exact prompt

````text
Update only the opening docstring in `backend/app/config.py` so it accurately describes the file as containing shared project settings and constants for Phases 1, 2 and 3.

Do not modify, remove, rename or reorder any constants or executable code. This is a documentation-only correction. Show me the exact change made.
````

### Actions and commands

1. Edited the docstring only (file-editing tool).
2. Ran this check:

```bash
cd /Users/tanmayireddy/Desktop/Inventory_Rebalancing_Task/backend && sed -n '1,14p' app/config.py && .venv/bin/python -m pytest -q -W error 2>&1 | tail -1 && cd .. && shasum -a 256 data/*.csv | diff - /private/tmp/claude-501/s/313885477307/scratchpad/csv_checksums_before.txt && echo "CSV checksums identical"
```

- *What it does:* prints the first 14 lines of `config.py`, re-runs all tests strictly, and checks the CSV fingerprints.
- *Result (exact):*

```text
"""Shared project settings and named constants for Phases 1, 2 and 3.

  * Phase 1: data folder, file names, required columns, closing-stock source labels.
  * Phase 2: demand windows, overstock cover days, shelf-life threshold,
    purchase-order buckets and overdue labels.
  * Phase 3: risk buffer, overstock severity limits, status and severity names.

These are planning assumptions kept in one place, not request parameters.
Later phases add their own settings here when they need them.
"""

from pathlib import Path

# backend/app/config.py -> project root is two folders up from backend/app
199 passed in 3.46s
CSV checksums identical
```

### My complete response

`BEGIN EXACT RESPONSE`

I updated the opening comment (docstring) in `backend/app/config.py`. Nothing else in the file changed, and all 199 tests still pass with warnings treated as errors.

**Before (lines 1–6):**
```python
"""Named constants and settings.

Phase 1 only needs the location of the data files and the expected
columns of each file. Business thresholds (demand windows, overstock
cover, risk buffer, Gemini row cap) are added in the phases that use them.
"""
```

**After (lines 1–10):**
```python
"""Shared project settings and named constants for Phases 1, 2 and 3.

  * Phase 1: data folder, file names, required columns, closing-stock source labels.
  * Phase 2: demand windows, overstock cover days, shelf-life threshold,
    purchase-order buckets and overdue labels.
  * Phase 3: risk buffer, overstock severity limits, status and severity names.

These are planning assumptions kept in one place, not request parameters.
Later phases add their own settings here when they need them.
"""
```

- **Code:** every constant and line of code is unchanged, in the same order. The rest of the file now sits 4 lines lower, so the file is 140 lines instead of 136.
- **Data:** the CSV checksums still match the originals.
- **No other files** were touched.

I'm waiting for your review and approval of Phase 3.

`END EXACT RESPONSE`

## 5.7 Display request for a file at the wrong path

### Exact prompt

````text
Please display the complete current contents of:

backend/app/test_projection.py

Important:
- Do not modify or create any files.
- Do not run formatting or refactoring.
- Do not make any code changes.
- Display the entire file, from the first line to the last line.
    •        •    Do not shorten the output or replace sections with summaries.
````

### Command used

```bash
cd /Users/tanmayireddy/Desktop/Inventory_Rebalancing_Task && ls backend/app/test_projection.py 2>&1; find . -path ./backend/.venv -prune -o -name "test_projection.py" -print
```

- *What it does:* checks whether the requested file exists, and searches the project for any file with that name.
- *Why:* the test files are in `backend/tests/`, not `backend/app/`.
- *Result (exact):*

```text
ls: backend/app/test_projection.py: No such file or directory
./backend/tests/test_projection.py
```

### Response

- My exact opening sentence: "There is no `backend/app/test_projection.py`. The only file with that name is `backend/tests/test_projection.py`, the Phase 3 projection test file. Here it is in full, lines 1–121. I didn't modify anything."
- **Summary:** the reply then showed all 121 lines of `backend/tests/test_projection.py` (the file is unchanged since; its tests are listed in Part 6.1).

## 5.8 Display of `backend/tests/test_classification.py` and the misleading comment

### Exact prompt

````text
Please share the complete contents of:

backend/tests/test_classification.py
````

### Action and response

- Action: read the file (no change).
- My exact opening sentence: "Here is `backend/tests/test_classification.py` in full, lines 1–373. I didn't modify anything."
- **Summary:** the reply showed all 373 lines (the version before the comment fix).
- My exact closing note:

`BEGIN EXACT RESPONSE`

Two things in this file worth knowing before you approve:

1. **A comment that overstates what is tested.** `test_unknown_stockout_is_not_assessable_and_risk_not_checked` says "Even a projection that would trigger does not create Stockout Risk."
   - That only holds for the `closing_positive_unmet_unknown` case: closing 100 with ADD 200 would go below 0.
   - In the other two cases closing stock is unknown, so no projection is made at all. Those cases still correctly check Not Assessable, but not the "would trigger" part.
   - The fix is a one-line comment change, which I can make if you approve.
2. **An artificial precedence test.** As noted in the Phase 3 report, `test_stockout_risk_beats_overstock_inputs` passes in a trigger date by hand. Stockout Risk and Overstock can't both occur naturally under the approved rules, so this test only proves the order of the checks.

`END EXACT RESPONSE`

## 5.9 Correction: test comment

### Exact prompt

````text
In `backend/tests/test_classification.py`, make only the following documentation correction.

Find the comment inside `test_unknown_stockout_is_not_assessable_and_risk_not_checked`:

```python
# Even a projection that would trigger does not create Stockout Risk.
```

Replace it with:

```python
# For positive known closing with unknown unmet demand, the projection
# would trigger, but the unknown stockout state prevents Stockout Risk.
```

Important:
- Do not modify any test logic, assertions, application code, or other comments.
- This is strictly a comment-only correction.
- Show me the exact change made.
- Confirm that no other files were modified.
````

### Actions and commands

1. Replaced the one comment (file-editing tool).
2. Ran this check:

```bash
cd /Users/tanmayireddy/Desktop/Inventory_Rebalancing_Task && sed -n '88,99p' backend/tests/test_classification.py && find . -path ./backend/.venv -prune -o -name __pycache__ -prune -o -name .pytest_cache -prune -o -type f -newer backend/app/config.py -print && cd backend && .venv/bin/python -m pytest -q -W error 2>&1 | tail -1 && cd .. && shasum -a 256 data/*.csv | diff - /private/tmp/claude-501/s/313885477307/scratchpad/csv_checksums_before.txt && echo "CSV checksums identical"
```

| Part | What it does (simple) |
|---|---|
| `sed -n '88,99p'` | Prints lines 88–99 to show the edited test. |
| `find ... -newer backend/app/config.py` | Lists files changed after the docstring fix, to prove only one file changed. |
| `pytest -q -W error` | Re-runs all tests strictly. |
| `shasum ... diff` | Checks the CSV fingerprints. |

- *Result (exact):*

```text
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
./backend/tests/test_classification.py
199 passed in 3.35s
CSV checksums identical
```

### My complete response

`BEGIN EXACT RESPONSE`

I replaced the comment in `backend/tests/test_classification.py`. Only that comment changed, and all 199 tests still pass.

**Before (line 96):**
```python
    # Even a projection that would trigger does not create Stockout Risk.
```

**After (lines 96–97):**
```python
    # For positive known closing with unknown unmet demand, the projection
    # would trigger, but the unknown stockout state prevents Stockout Risk.
```

**Checks:**
- **Only this comment changed:** no test logic, assertions or other comments in the file were touched. The file is one line longer, because the new comment takes two lines.
- **No other files changed:** `test_classification.py` is the only file modified since the earlier `config.py` docstring fix.
- **Tests:** 199 passed with warnings treated as errors.
- **CSVs:** the checksums still match the originals.

I'm waiting for your review and approval of Phase 3.

`END EXACT RESPONSE`

## 5.10 Display of `backend/tests/test_phase3_leakage.py`

### Exact prompt

````text
Please display the complete current contents of:

backend/tests/test_phase3_leakage.py

Important:
- Do not modify or create any files.
- Do not run formatting or refactoring.
- Do not make any code changes.
- Display the entire file, from the first line to the last line.
- Do not shorten the output or replace sections with summaries.
````

### Action and response

- Action: read the file (no change).
- My exact opening sentence: "Here is `backend/tests/test_phase3_leakage.py` in full, lines 1–103. I didn't modify anything."
- **Summary:** the reply showed all 103 lines (unchanged since; its tests are listed in Part 6.1).

## 5.11 Summary of all Phase 3 corrections

| # | What was wrong | Found by | Fix | Effect on code or results |
|---|---|---|---|---|
| 1 | D11 plan wording: Stockout rows would get a "trigger date" | You, at the planning stage | `projected_stockout_date` only on Stockout Risk rows | Changed the plan before coding. No code had to be redone. |
| 2 | Report table: "D01/S005 (3 Dec... see below)" | Me, while displaying `classification.py` | Corrected to "D01/S005"; date is 4 December | Chat report only. No file changed. |
| 3 | `config.py` docstring said "Phase 1 only needs…" | Me, while displaying `config.py` | Docstring rewritten for Phases 1–3 | Comment only. 199 tests still pass. |
| 4 | Test comment claimed every case "would trigger" | Me, while displaying `test_classification.py` | Comment rewritten to name the one case where it applies | Comment only. 199 tests still pass. |
| 5 | A display was requested at `backend/app/test_projection.py` | Me, by checking the path | Showed `backend/tests/test_projection.py` and said so | None. |

---

# Part 6: Tests, final verification and approval

## 6.1 Phase 3 test cases (summary)

**`test_projection.py` (17 tests)**
- Horizon is lead time + 2 for lead times 2, 3 and 4 (3 tests).
- The projection covers D+1 to D+horizon; D is not projected again.
- The same ADD is subtracted every day; values are not rounded.
- A receipt is added on its expected date, not earlier; a receipt on the last horizon day counts, one after it does not.
- Trigger: checked before the receipt on the receipt day; exactly 0 triggers; staying at +0.01 does not; the earliest trigger day is reported.
- Negative values carry forward with no floor.
- ADD = 0 gives a flat projection and no trigger.
- No projection when closing stock or ADD is unknown (3 tests).

**`test_classification.py` (51 tests)**
- Stockout state for 10 combinations of closing stock and unmet demand.
- Stockout severity for 5 cases, including closing unknown with unmet > 0 (Critical) and closing 0 with unmet unknown (High).
- Rebuilt closing stock at 0 counts as a stockout.
- Not Assessable: 3 unknown-stockout cases; stockout unknown but projection still shown; ADD unknown; ADD = 0; conflict.
- Overstock boundaries at 30, 30.05, 45, 45.5, 60 and 61 days of cover, and the cover-30 projection staying positive.
- The approved boundary tests 2–5 (six-day horizon; positive stock with unmet demand and high cover; existing stockout with negative projection, with and without unmet demand; risk on the receipt day, exactly 0 on the receipt day, receipt one day earlier).
- Precedence: Stockout beats Stockout Risk; the order of checks puts Stockout Risk before Overstock (artificial test); status counts list all five statuses.
- One end-to-end run on made-up files: only the planned order is added, on its expected date; arrived, overdue and future orders are not.
- Real data on all 183 dates: 160 rows and counts adding to 160; date only on Stockout Risk rows; severity allowed only for Stockout and Overstock; Not Assessable only on 1–9 June and D07 on 21–22 Sep (1,480 total); full classification from 10 June; 66 stockouts in total; D05/S006 on 15 Sep is Healthy from 295; D07 on 23 Sep is classified with 12 observations; projection length equals the depot horizon on 30 Nov; the four 30 Nov stockouts are Critical with null date.

**`test_phase3_leakage.py` (18 tests)**
- 7 comparisons with inventory cut off at D (blueprint J).
- 7 comparisons with inventory cut off and the order file as known on D (approved stronger check).
- 20 Sep: D07/S014 gets 220 units on 21 Sep, nothing on 22 Sep.
- 21 Sep: PO001946 is overdue; D07/S014 is Not Assessable with no projection.
- 22 Sep: the arrival is not turned into stock; D07/S014 is Not Assessable with `missing_record`.
- CSV checksums unchanged.

**Why leakage matters here:** the projection now uses purchase orders. If the code used an order's *actual* arrival date (22 Sep) instead of its *expected* date (21 Sep) when analysing 20 September, past results would use information that wasn't known yet. Both comparisons would fail in that case.

## 6.2 Final verification

### Exact prompt

````text
Perform the final Phase 3 verification only.

1. Run the complete backend test suite with warnings treated as errors:
   `cd backend && .venv/bin/python -m pytest -q -W error`

2. Verify that all five original CSV files still have exactly the same SHA-256 checksums as the baseline saved at:
   `/private/tmp/claude-501/s/313885477307/scratchpad/csv_checksums_before.txt`

3. Confirm the final test count and whether all tests passed.
4. Confirm whether all five CSV checksums match.

Do not modify any files or implement Phase 4 or later phases. This is verification only. Report the actual results.
````

### Command

```bash
cd /Users/tanmayireddy/Desktop/Inventory_Rebalancing_Task/backend && .venv/bin/python -m pytest -q -W error 2>&1 | tail -3; cd .. && echo "--- baseline"; cat /private/tmp/claude-501/s/313885477307/scratchpad/csv_checksums_before.txt; echo "--- current"; shasum -a 256 data/*.csv; echo "--- diff"; shasum -a 256 data/*.csv | diff - /private/tmp/claude-501/s/313885477307/scratchpad/csv_checksums_before.txt && echo "All 5 CSV checksums identical"
```

- *What it does:* runs every test strictly, prints the saved baseline fingerprints and the current ones, and compares them.
- *Result (exact):*

```text
........................................................................ [ 72%]
.......................................................                  [100%]
199 passed in 3.32s
--- baseline
9bd7110aa4ecec8506f6f3efeeabe0941ce31071348282f122f606416a98bdda  data/daily_inventory.csv
5d04a17b754268bbf4eff611324b9932e972e41d9fed6b71ac3233a8e6e269ac  data/depot_transfers.csv
6b2da5d32e351a331722ea4a4eef71584a5b17a7351cefae5d83042f8cc7248e  data/depots.csv
d4aaf57dd29d4d347b3ff8929bd69d4df60dcdee402c82b26230d2d0168eb21c  data/purchase_orders.csv
1aab8a976966069ed1b60f3cc1f6ebdb8ccbb43a59fff099d88f39383e23fa14  data/skus.csv
--- current
9bd7110aa4ecec8506f6f3efeeabe0941ce31071348282f122f606416a98bdda  data/daily_inventory.csv
5d04a17b754268bbf4eff611324b9932e972e41d9fed6b71ac3233a8e6e269ac  data/depot_transfers.csv
6b2da5d32e351a331722ea4a4eef71584a5b17a7351cefae5d83042f8cc7248e  data/depots.csv
d4aaf57dd29d4d347b3ff8929bd69d4df60dcdee402c82b26230d2d0168eb21c  data/purchase_orders.csv
1aab8a976966069ed1b60f3cc1f6ebdb8ccbb43a59fff099d88f39383e23fa14  data/skus.csv
--- diff
All 5 CSV checksums identical
```

### My complete verification response

`BEGIN EXACT RESPONSE`

# Final Phase 3 verification

All 199 tests passed with warnings treated as errors, and all five CSV checksums match the saved originals.

**1. Test suite**

`cd backend && .venv/bin/python -m pytest -q -W error`:
```text
199 passed in 3.32s
```
There were no failures, errors or warnings.

**2. CSV checksums**

| File | SHA-256 (baseline and current, identical) |
|---|---|
| `daily_inventory.csv` | `9bd7110aa4ecec8506f6f3efeeabe0941ce31071348282f122f606416a98bdda` |
| `depot_transfers.csv` | `5d04a17b754268bbf4eff611324b9932e972e41d9fed6b71ac3233a8e6e269ac` |
| `depots.csv` | `6b2da5d32e351a331722ea4a4eef71584a5b17a7351cefae5d83042f8cc7248e` |
| `purchase_orders.csv` | `d4aaf57dd29d4d347b3ff8929bd69d4df60dcdee402c82b26230d2d0168eb21c` |
| `skus.csv` | `1aab8a976966069ed1b60f3cc1f6ebdb8ccbb43a59fff099d88f39383e23fa14` |

`diff` between the current checksums and `/private/tmp/claude-501/s/313885477307/scratchpad/csv_checksums_before.txt` showed no differences.

I didn't modify any files during this check, and I haven't started Phase 4.

`END EXACT RESPONSE`

## 6.3 Test results summary

| File | Phase | Passed |
|---|---|---|
| `test_data_loader.py` | 1 | 15 |
| `test_cleaning.py` | 1 | 20 |
| `test_source_files_unchanged.py` | 1 | 1 |
| `test_demand.py` | 2 | 37 |
| `test_purchase_orders.py` | 2 | 23 |
| `test_phase2_leakage.py` | 2 | 17 |
| `test_projection.py` | 3 | 17 |
| `test_classification.py` | 3 | 51 |
| `test_phase3_leakage.py` | 3 | 18 |
| **Total** | | **199 passed, 0 failed, 0 warnings** |

All strict runs during Phase 3 passed: 3.32s (implementation), 3.46s (after the docstring fix), 3.35s (after the comment fix), 3.32s (final verification).

## 6.4 Approval

### Exact approval prompt

````text
I have reviewed the Phase 3 implementation, its tests, and the final verification results.

I approve Phase 3.

All 199 tests passed with warnings treated as errors, and all five original CSV checksums match the saved baseline.

Do not start Phase 4 yet. Wait for my separate instructions and approval for Phase 4.
````

### Action

- Updated my memory note outside the project (`phase-gated-workflow.md`) to record that Phase 3 was approved on 2026-12-08 with 199 tests passing and that Phase 4 had not started.

### My complete response

`BEGIN EXACT RESPONSE`

Noted: Phase 3 is approved. I won't start Phase 4 until you send separate instructions and approval.

**Where the project stands:**
- **Phases 1–3:** done and approved, with 199 tests passing and the original CSVs unchanged.
- **Documentation:** `IMPLEMENTATION_LOG_PHASES_1_2.md` covers Phases 1–2. Phase 3 isn't written up yet; I can produce a matching log for it whenever you're ready.
- **Phase 4 scope (agreed under D12):** the API endpoints, the full per-date result, reason text, depot capacity and per-row warnings.

I updated my memory note (outside the project folder) to record that Phase 3 is approved and Phase 4 hasn't started.

`END EXACT RESPONSE`

---

# Part 7: Final Phase 3 application code

These are the two new application files exactly as they are in the project now. Neither changed after implementation.

## 7.1 `backend/app/projection.py` (71 lines)

```python
"""Daily projected stock for one depot-SKU (blueprint section D, decision reference 5).

Approved rules:
  * Horizon: D+1 through D+(lead time + 2), inclusive. D itself is not re-projected (D3).
  * Forecast demand on every projected day = average daily demand (ADD) (D1).
  * Each day:  stock before receipt = previous end-of-day stock - forecast demand
               end-of-day stock     = stock before receipt + planned receipts that day
  * The trigger is checked on the stock BEFORE that day's receipt: <= 0 (D2).
  * Negative values are carried forward exactly as calculated (D4).
  * Only planned incoming orders are passed in. Arrived orders are already in
    closing stock and overdue orders are excluded (Phase 2).
"""

from __future__ import annotations

import pandas as pd

from app import config
from app.demand import to_timestamp


def risk_horizon_days(lead_time_days: int) -> int:
    """How many future days to project: lead time + 2-day buffer."""
    return int(lead_time_days) + config.RISK_BUFFER_DAYS


def project_stock(
    closing_stock,
    average_daily_demand,
    analysis_date,
    horizon_days: int,
    receipts_by_date: dict[pd.Timestamp, int],
) -> tuple[list[dict], pd.Timestamp | None]:
    """Project stock day by day from end of day D.

    Returns (daily rows, first day whose stock before receipt is <= 0 or None).
    Returns ([], None) when closing stock or ADD is unknown: no projection.

    Example: closing 50, ADD 30, 100 units expected on D+2
      D+1: before 20,  end 20
      D+2: before -10, end 90   -> first trigger day is D+2
    """
    if pd.isna(closing_stock) or pd.isna(average_daily_demand):
        return [], None

    start = to_timestamp(analysis_date)
    demand_per_day = float(average_daily_demand)
    stock = float(closing_stock)  # projected end-of-day stock on D = closing stock

    days = []
    first_trigger_day = None
    for offset in range(1, horizon_days + 1):
        day = start + pd.Timedelta(days=offset)
        receipts = int(receipts_by_date.get(day, 0))

        stock_before_receipt = stock - demand_per_day
        stock = stock_before_receipt + receipts

        days.append(
            {
                "date": day,
                "forecast_demand": demand_per_day,
                "planned_receipts": receipts,
                "stock_before_receipt": stock_before_receipt,
                "projected_eod_stock": stock,
            }
        )
        if first_trigger_day is None and stock_before_receipt <= 0:
            first_trigger_day = day

    return days, first_trigger_day
```

## 7.2 `backend/app/classification.py` (166 lines)

```python
"""Main status and severity for every depot-SKU on date D (blueprint F, decision reference 5, 7, 8).

Order of checks for one pair:
  1. Conflicting rows on D                         -> Not Assessable (D9)
  2. Stockout true  (closing <= 0 OR unmet > 0)    -> Stockout, Critical or High
  3. Stockout unknown                              -> Not Assessable, risk not checked (D5)
  4. Stockout false, ADD unknown                   -> Not Assessable (D6)
  5. Stock before receipt <= 0 within the horizon  -> Stockout Risk, severity null (D2, D10)
  6. Days of cover unknown (ADD = 0)               -> Not Assessable (D7)
  7. Days of cover > 30                            -> Overstock, Low / Medium / High (D8)
  8. Otherwise                                     -> Healthy / Normal, severity null (D10)

projected_stockout_date is filled only for Stockout Risk rows (D11). A projection
is still produced whenever closing stock and ADD are known, for any status.
Comparisons use unrounded values.
"""

from __future__ import annotations

import pandas as pd

from app import config, demand, projection
from app import purchase_orders as po


# ---------------------------------------------------------------------------
# Small rules
# ---------------------------------------------------------------------------


def stockout_state(closing_stock, unmet_demand) -> bool | None:
    """True, False, or None when neither side of the condition is established."""
    closing_known = not pd.isna(closing_stock)
    unmet_known = not pd.isna(unmet_demand)

    if (closing_known and closing_stock <= 0) or (unmet_known and unmet_demand > 0):
        return True
    if closing_known and unmet_known:
        return False  # closing > 0 and unmet == 0
    return None


def stockout_severity(unmet_demand) -> str:
    """Critical when unmet demand is confirmed above 0, otherwise High."""
    if not pd.isna(unmet_demand) and unmet_demand > 0:
        return config.SEVERITY_CRITICAL
    return config.SEVERITY_HIGH


def overstock_severity(days_of_cover) -> str | None:
    """Low / Medium / High when days of cover > 30, else None (not Overstock)."""
    if pd.isna(days_of_cover) or days_of_cover <= config.OVERSTOCK_COVER_DAYS:
        return None
    if days_of_cover <= config.OVERSTOCK_LOW_MAX_DAYS:
        return config.SEVERITY_LOW
    if days_of_cover <= config.OVERSTOCK_MEDIUM_MAX_DAYS:
        return config.SEVERITY_MEDIUM
    return config.SEVERITY_HIGH


def classify_pair(
    closing_stock,
    unmet_demand,
    average_daily_demand,
    days_of_cover,
    has_conflict: bool,
    first_trigger_day,
) -> tuple[str, str | None, pd.Timestamp | None]:
    """Return (main_status, severity, projected_stockout_date) for one pair.

    first_trigger_day comes from projection.project_stock().
    """
    if has_conflict:
        return config.STATUS_NOT_ASSESSABLE, None, None

    state = stockout_state(closing_stock, unmet_demand)
    if state is True:
        return config.STATUS_STOCKOUT, stockout_severity(unmet_demand), None
    if state is None:
        return config.STATUS_NOT_ASSESSABLE, None, None

    # From here Stockout is false: closing stock is known and above 0.
    if pd.isna(average_daily_demand):
        return config.STATUS_NOT_ASSESSABLE, None, None
    if first_trigger_day is not None:
        return config.STATUS_RISK, None, first_trigger_day
    if pd.isna(days_of_cover):
        return config.STATUS_NOT_ASSESSABLE, None, None

    severity = overstock_severity(days_of_cover)
    if severity is not None:
        return config.STATUS_OVERSTOCK, severity, None
    return config.STATUS_HEALTHY, None, None


# ---------------------------------------------------------------------------
# Whole date
# ---------------------------------------------------------------------------


def _receipts_lookup(receipts_by_date: pd.DataFrame) -> dict:
    """{(depot_id, sku_id): {expected date: quantity}} for planned receipts."""
    lookup: dict = {}
    for r in receipts_by_date.itertuples(index=False):
        lookup.setdefault((r.depot_id, r.sku_id), {})[r.expected_arrival_date] = int(r.quantity)
    return lookup


def classify_date(
    inventory: pd.DataFrame,
    purchase_orders: pd.DataFrame,
    depots: pd.DataFrame,
    skus: pd.DataFrame,
    analysis_date,
    depot_ids: list[str],
    sku_ids: list[str],
) -> pd.DataFrame:
    """Phase 2 metrics plus projection, status and severity for all pairs on D.

    Added columns: risk_horizon_days, projection, projected_stockout_date,
    main_status, severity.
    """
    result = demand.demand_metrics_for_date(inventory, skus, analysis_date, depot_ids, sku_ids)

    orders = po.classify_orders(purchase_orders, analysis_date)
    receipts = _receipts_lookup(po.planned_receipts_by_date(orders))
    lead_times = depots.set_index("depot_id")["replenishment_lead_time_days"]

    horizons, projections, stockout_dates, statuses, severities = [], [], [], [], []
    for (depot_id, sku_id), row in result.iterrows():
        horizon = projection.risk_horizon_days(lead_times[depot_id])
        days, first_trigger_day = projection.project_stock(
            row["closing_stock"],
            row["average_daily_demand"],
            analysis_date,
            horizon,
            receipts.get((depot_id, sku_id), {}),
        )
        status, severity, stockout_date = classify_pair(
            row["closing_stock"],
            row["unmet_demand"],
            row["average_daily_demand"],
            row["days_of_cover"],
            bool(row["has_conflict"]),
            first_trigger_day,
        )
        horizons.append(horizon)
        projections.append(days)
        stockout_dates.append(stockout_date)
        statuses.append(status)
        severities.append(severity)

    result["risk_horizon_days"] = pd.array(horizons, dtype="Int64")
    result["projection"] = projections
    result["projected_stockout_date"] = pd.to_datetime(
        pd.Series(stockout_dates, index=result.index, dtype="object")
    )
    result["main_status"] = statuses
    result["severity"] = pd.array(severities, dtype="string")
    return result


def status_counts(classified: pd.DataFrame) -> dict[str, int]:
    """Rows per main status. Always lists all five statuses."""
    counts = classified["main_status"].value_counts()
    return {status: int(counts.get(status, 0)) for status in config.ALL_STATUSES}
```

---

# Part 8: Project state at the end of Phase 3

## 8.1 Folder structure

```text
Inventory_Rebalancing_Task/
├── .gitignore
├── IMPLEMENTATION_LOG_PHASES_1_2.md
├── IMPLEMENTATION_LOG_PHASE_3.md          (this document)
├── Inventory_Rebalancing_Agent_Final_Decision_Reference.pdf
├── PROBLEM_STATEMENT.md
├── blueprint.md
├── data/                                   (original CSVs, unchanged)
│   ├── daily_inventory.csv
│   ├── depot_transfers.csv
│   ├── depots.csv
│   ├── purchase_orders.csv
│   └── skus.csv
└── backend/
    ├── .venv/                              (virtual environment, ignored by git)
    ├── pytest.ini
    ├── requirements.txt
    ├── app/
    │   ├── __init__.py
    │   ├── config.py                       (Phase 3 constants added, docstring updated)
    │   ├── data_loader.py
    │   ├── cleaning.py
    │   ├── demand.py
    │   ├── purchase_orders.py
    │   ├── projection.py                   (new in Phase 3)
    │   └── classification.py               (new in Phase 3)
    └── tests/
        ├── __init__.py
        ├── conftest.py
        ├── test_data_loader.py
        ├── test_cleaning.py
        ├── test_source_files_unchanged.py
        ├── test_demand.py
        ├── test_purchase_orders.py
        ├── test_phase2_leakage.py
        ├── test_projection.py              (new in Phase 3)
        ├── test_classification.py          (new in Phase 3, one comment later corrected)
        └── test_phase3_leakage.py          (new in Phase 3)
```

## 8.2 What is complete

| Phase | Work | Status |
|---|---|---|
| 1 | Loading, validation, cleaning | Approved |
| 2 | Demand metrics, purchase-order groups | Accepted |
| 3 | Projection, classification, severity, precedence | **Approved**, 199 tests passing |

## 8.3 What is not implemented yet

- Reason text, depot capacity, per-row warnings and `analysis.py` (Phase 4, under D12).
- FastAPI endpoints and response schemas (Phase 4).
- React frontend (Phase 5).
- Gemini summary, fallback, `.env.example`, the 30 November example in `examples/`, and the README (Phase 6).
- Consecutive days out (open point 4) and the extra unconfirmed-stockout warning (open point 5).
- Transfer recommendations (Phase 7, stretch goal).

## 8.4 What happened next

After Phase 3 was approved, Phase 4 planning began (decisions P4-1 to P4-9 and a test-plan correction for 21 September D07). That work is outside the scope of this log and is not documented here. Phase 4 has **not** been implemented.

---

## Appendix: the exact prompt for this documentation task

````text
Create `IMPLEMENTATION_LOG_PHASE_3.md` documenting the complete Phase 3 implementation.

Follow the same structure, detail and documentation standards as `IMPLEMENTATION_LOG_PHASES_1_2.md`.

Include all Phase 3 prompts, Claude responses, approved decisions (D1–D12), commands, actual outputs, files created or modified, implementation explanations, tests and results, corrections, clarifications and approval messages.

Explain what was implemented, why it was needed, and how it works in simple beginner-friendly language.

Important:
- Use only information supported by the actual conversation and project records. Do not invent or assume anything.
- Preserve exact formulas, business rules, test counts and verification results.
- Do not modify application code, tests, datasets or any existing documentation.
- Do not start Phase 4 or install anything.

After creating the log, report its location and confirm that no other files were modified.
````
