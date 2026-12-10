# Inventory Rebalancing Agent

A small web application that reviews end-of-day inventory for a consumer-goods distributor with 8 depots and 20 products (SKUs), 160 depot-SKU combinations in all, using data from 1 June 2026 to 30 November 2026.

![Dashboard on 30 Nov 2026](docs/screenshots/dashboard_2026-11-30.png)

The AI summary wording varies between runs; the saved example is in section 10.4.

For a date you choose, it treats that date as "today" and:

1. Detects every depot-SKU combination that is in **Stockout**, at **Stockout Risk** or in **Overstock**. Combinations without a problem are **Healthy / Normal**, and those that cannot be judged safely from the data are **Not Assessable**.
2. Flags each one with a status, a severity where one applies, the numbers behind it and a one-sentence reason.
3. Summarises the day for a planner in plain English, using Google Gemini.

As a stretch goal, it also suggests stock transfers between depots for planner review (see [Transfer suggestions](#7-transfer-suggestions-stretch-goal)).

### How the work is divided

| Part | What it does |
|---|---|
| Python rules engine (FastAPI backend) | Every calculation, status, severity, projection, reason sentence and transfer suggestion. The same input always gives the same result. |
| Gemini (summary only) | Turns the Python results into a short plain-English summary. It does not calculate, classify or call tools, and its reply is checked before it is shown. |
| Rule-based fallback (Python) | If Gemini is unavailable (no API key, network error, quota limit, or a reply that fails the check), the page says "AI summary unavailable." and shows a summary written by Python from the same results. Everything else keeps working. |
| React page | Date picker, status counts, AI summary, depot capacity, a filterable and sortable table with row details, and the transfer suggestions. It only displays what the backend returns. |

### Daily checking

The application analyses any selected date as if it were today, using only the information available at the end of that day: later inventory rows, orders placed later and arrivals that happened later are ignored, so a past date is analysed exactly as it could have been on that day. It runs on demand when you pick a date rather than on a schedule; adding a daily scheduled run is the first item under [improvements](#93-improvements-in-priority-order).

---

## 1. Quick start

You need Python and Node.js (tested with Python 3.14.7 and Node 26.9.0). The Gemini key is optional; without it the app shows the rule-based summary.

macOS / Linux:

```bash
# terminal 1: backend, from the project folder
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env              # optional: add your Gemini key and model (section 3.3)
python -m uvicorn app.main:app

# terminal 2: frontend, from the project folder
cd frontend
npm install
npm run dev
```

Windows (PowerShell; not tested on Windows):

```powershell
# terminal 1: backend, from the project folder
cd backend
py -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env            # optional: add your Gemini key and model (section 3.3)
python -m uvicorn app.main:app

# terminal 2: frontend, from the project folder
cd frontend
npm install
npm run dev
```

Then open <http://localhost:5173>. The page opens on 30 November 2026.

---

## 2. Contents

- [1. Quick start](#1-quick-start)
- [3. Detailed setup](#3-detailed-setup)
- [4. Project structure](#4-project-structure)
- [5. Definitions](#5-definitions)
- [6. How the agent works](#6-how-the-agent-works)
- [7. Transfer suggestions (stretch goal)](#7-transfer-suggestions-stretch-goal)
- [8. Data-quality issues](#8-data-quality-issues)
- [9. Assumptions, limitations and improvements](#9-assumptions-limitations-and-improvements)
- [10. Example output (30 November 2026)](#10-example-output-30-november-2026)
- [11. Testing](#11-testing)
- [12. AI tools used](#12-ai-tools-used)
- [13. Design references](#13-design-references)

---

## 3. Detailed setup

Commands are given for macOS / Linux and for Windows where they differ. The Windows commands are the standard equivalents but have not been tested on Windows.

### 3.1 Get the code

From GitHub:

```bash
git clone https://github.com/Tanmayi2803/Inventory-Rebalancing-Agent.git
cd Inventory-Rebalancing-Agent
```

From a zip file: unzip it and open a terminal in the unzipped project folder (the one that contains `backend/`, `frontend/` and `data/`). Its name may differ from the repository name.

Every command below starts from that project folder. The project does not include `backend/.env`, `backend/.venv/` or `frontend/node_modules/`; you create them in the steps below.

### 3.2 Prerequisites

- Python and pip. Tested with Python 3.14.7.
- Node.js and npm. Tested with Node 26.9.0 and npm 11.19.1.
- Optional: a free Google AI Studio API key, for the AI summary.

These are the versions the project was tested with, not minimum versions.

### 3.3 Gemini API key (optional)

The key goes in `backend/.env`, which you create from the template `backend/.env.example`.

macOS / Linux:

```bash
cd backend
cp .env.example .env
```

Windows:

```powershell
cd backend
copy .env.example .env
```

`GEMINI_MODEL` is already filled in with `gemini-3.5-flash-lite`, the model the project was tested with. Edit `backend/.env` and add only your key:

```
GEMINI_API_KEY=<your Google AI Studio API key>
GEMINI_MODEL=gemini-3.5-flash-lite
```

- To use another free-tier model, change `GEMINI_MODEL`. A leading `models/` is accepted and removed.
- Only the Python backend reads these values. The key is sent to Google in a request header, never in a URL, an API response, a log line or the frontend.
- `backend/.env` is listed in `.gitignore`. Do not commit it or include it in a zip.
- Restart the backend after changing `.env`; it is read once at startup.

If either value is blank or missing (spaces count as blank), the backend makes no Gemini request. `/api/summary` still answers normally, with `ai_status` set to `unavailable`, and the page says "AI summary unavailable." and shows the rule-based summary. The backend terminal shows `AI summary unavailable for <date>: GEMINI_API_KEY or GEMINI_MODEL is not set`. Everything else works as usual.

### 3.4 Backend (FastAPI)

Create a virtual environment inside `backend/`, install the pinned packages into it (nothing is installed globally), then start the server.

macOS / Linux:

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m uvicorn app.main:app
```

Windows (PowerShell):

```powershell
cd backend
py -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python -m uvicorn app.main:app
```

In Windows Command Prompt, activate with `.venv\Scripts\activate.bat` instead.

The API runs at <http://127.0.0.1:8000>. At startup the backend reads the five CSV files in `data/` once, read-only, and checks them; cleaning happens in memory and the files are never changed. If a file is missing or cannot be used safely, startup stops with an error naming the file and the problem.

When you open a new terminal later, activate the virtual environment again before running `python -m uvicorn app.main:app`.

### 3.5 Frontend (React + Vite)

In a second terminal:

```bash
cd frontend
npm install
npm run dev
```

The commands are the same on Windows. Open <http://localhost:5173>.

The frontend always uses port 5173 (Vite `strictPort`): the backend only accepts browser requests from `http://localhost:5173` and `http://127.0.0.1:5173` (CORS), and the frontend calls the backend at `http://127.0.0.1:8000`.

### 3.6 Check that it works

1. Open <http://127.0.0.1:8000/api/health> in a browser. It should show:

   ```json
   {"status":"ok","datasets_loaded":5,"exact_duplicate_rows_removed_total":15,"conflicting_keys":0,"reconstructed_closing_rows":58}
   ```

   The interactive API documentation is at <http://127.0.0.1:8000/docs>.
2. Open <http://localhost:5173>. The page opens on 30 November 2026 and the status cards show Stockout 4, Stockout Risk 7, Overstock 4, Healthy / Normal 145 and Not Assessable 0.
3. The "Daily summary" panel shows either "AI summary (gemini-3.5-flash-lite)" followed by the AI text, or "AI summary unavailable." followed by the rule-based summary.

### 3.7 Troubleshooting

| Symptom | Cause and fix |
|---|---|
| The page says "Backend not reachable at http://127.0.0.1:8000. Start the backend and reload this page." | The backend is not running. Start it (section 3.4) and reload the page. |
| The backend does not start because port 8000 is in use | Another program is using port 8000. Stop it: find it with `lsof -i :8000` (macOS / Linux) or `netstat -ano \| findstr :8000` (Windows). The frontend expects the backend on port 8000. |
| `npm run dev` stops because port 5173 is in use | Stop the other program on port 5173. The frontend does not move to another port, because the backend only accepts requests from port 5173. |
| "AI summary unavailable." | Look at the backend terminal: the line `AI summary unavailable for <date>: <reason>` gives the cause, for example a missing key or model, an HTTP error from Google such as a quota limit, a timeout, or a reply rejected by the output check. Fix the cause if needed and reload the page; failures are not cached, so the summary is requested again. |
| `pip install -r requirements.txt` fails | Check your Python version with `python --version`. The project was tested with Python 3.14.7, and every package in `requirements.txt` is pinned to an exact version, so an older Python may not be able to install them. |
| Changes to `backend/.env` have no effect | Restart the backend. |
| The backend stops at startup with a data error | A CSV file in `data/` is missing, renamed or changed. The error names the file and the problem. The five original files must be in `data/` with their original names. |
| An API call returns HTTP 400 | The date is missing, not in `YYYY-MM-DD` form, or outside 2026-06-01 to 2026-11-30. The message says which. |
| Windows PowerShell refuses to run `Activate.ps1` | PowerShell's execution policy blocks scripts. Run `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` in that terminal, or use Command Prompt and `.venv\Scripts\activate.bat`. |

---

## 4. Project structure

```
.
├── README.md
├── PROBLEM_STATEMENT.md                  the task brief
├── blueprint.md                          design blueprint (main design reference)
├── IMPLEMENTATION_LOG_PHASES_1_2.md      build log and decisions, phases 1-2
├── IMPLEMENTATION_LOG_PHASE_3.md         build log and decisions, phase 3
├── .gitignore
├── data/                                 the five original CSV files (read only, never changed)
├── docs/screenshots/                     screenshots of the running app
├── examples/                             saved output for 30 November 2026 (section 10)
├── backend/
│   ├── .env.example                      template for backend/.env (Gemini key and model)
│   ├── requirements.txt                  pinned Python packages
│   ├── pytest.ini                        test settings
│   ├── app/
│   │   ├── main.py                       FastAPI app: five GET endpoints, date check, CORS
│   │   ├── config.py                     every threshold, label and setting in one place; loads backend/.env
│   │   ├── data_loader.py                reads and validates the five CSV files
│   │   ├── cleaning.py                   duplicates, conflicts, closing-stock rebuild, missing rows
│   │   ├── demand.py                     average daily demand, unmet demand, days of cover, target and excess stock
│   │   ├── purchase_orders.py            purchase-order status as known on the selected date
│   │   ├── projection.py                 day-by-day projected stock over the risk horizon
│   │   ├── classification.py             status and severity for each depot-SKU
│   │   ├── analysis.py                   the full result for a date: reasons, warnings, depot capacity
│   │   ├── summaries.py                  rule-based summary and the /api/summary response
│   │   ├── gemini_client.py              Gemini request, prompt and output check
│   │   ├── transfers.py                  transfer suggestions (stretch goal)
│   │   └── schemas.py                    response formats
│   ├── scripts/
│   │   ├── data_quality_report.py        prints the data-quality figures used in this README
│   │   ├── save_example.py               writes the files in examples/
│   │   └── transfer_candidates.py        prints the transfer figures used in this README
│   └── tests/                            pytest tests (section 11)
└── frontend/
    ├── package.json                      React, Vite and Vitest versions and scripts
    ├── vite.config.js                    fixed port 5173
    ├── index.html
    └── src/
        ├── main.jsx, App.jsx             page layout and data loading
        ├── api.js                        the only code that calls the backend
        ├── format.js, tableLogic.js      number formatting, filtering and sorting
        ├── styles.css
        ├── components/                   date picker, status cards, summary, capacity, filters,
        │                                 table, row details, transfer suggestions
        └── *.test.js                     Vitest tests (section 11)
```

`backend/.env`, `backend/.venv/` and `frontend/node_modules/` are created during setup and are not part of the project files.

---

## 5. Definitions

Every calculation is for the end of the selected day D. Only rows and facts dated on or before D are used. A value that is unknown stays unknown (`null` in the API, "—" on the page); it is never replaced by zero. All comparisons use unrounded numbers; rounding is only for display.

All thresholds are named constants in `backend/app/config.py`, and the order of checks is in `backend/app/classification.py`.

### 5.0 At a glance

| Status | In plain words | Severity |
|---|---|---|
| **Stockout** | The depot ran out on the selected day: closing stock is 0 or below, or customers wanted stock that was not sold. | Critical (demand went unmet) or High (no stock left, no unmet demand confirmed) |
| **Stockout Risk** | No stockout yet, but at the recent rate of demand the stock is projected to run out before a new order could arrive. | none |
| **Overstock** | More than 30 days of stock at the recent rate of demand. | Low (over 30 and up to 45 days), Medium (over 45 and up to 60), High (over 60) |
| **Healthy / Normal** | Every check ran and none found a problem. | none |
| **Not Assessable** | The data for that day is not enough to judge safely, so no status is guessed. | none |

### 5.1 Order of checks

Each depot-SKU gets exactly one main status. The checks run in this order and the first one that applies wins:

| # | Condition on D | Main status | Severity |
|---|---|---|---|
| 1 | Conflicting inventory rows for the same date, depot and SKU | **Not Assessable** | none |
| 2 | Closing stock ≤ 0, or unmet demand > 0 | **Stockout** | Critical or High |
| 3 | Not enough data to decide whether there is a stockout | **Not Assessable** | none |
| 4 | Average daily demand unknown | **Not Assessable** | none |
| 5 | Projected stock before receipts ≤ 0 on any day in the risk horizon | **Stockout Risk** | none |
| 6 | Average daily demand is 0, so days of cover is unknown | **Not Assessable** | none |
| 7 | Days of cover > 30 | **Overstock** | Low, Medium or High |
| 8 | None of the above | **Healthy / Normal** | none |

Alongside the main status, a row can carry secondary information that never changes the status: overdue orders, potential shelf-life exposure and data-quality warnings.

### 5.2 Stockout

Rule: closing stock ≤ 0 or unmet demand > 0. Either one is enough.

| Severity | Condition |
|---|---|
| Critical | Unmet demand is confirmed above 0 |
| High | Closing stock ≤ 0 and no unmet demand is confirmed |

Why: a stockout is something that has already happened on D, so it is judged from that day's facts, not from a forecast. Customers asked for stock that was not sold, or the depot has nothing left. Positive closing stock does not cancel demand that went unmet that day. Severity depends only on whether customers were actually turned away; there is no percentage cutoff for unmet demand.

Example (30 November 2026): D01 Mumbai, Sunflower Oil 1L. Customers demanded 50 units, 0 were sold and closing stock is 0, so unmet demand is 50 and the row is **Stockout**, Critical. Its purchase order PO000059 is 22 days late and is not counted as stock. All four stockouts on 30 November are Critical; there is no High stockout that day.

### 5.3 Stockout Risk

Rule: checked only when there is no stockout. The row is **Stockout Risk** when the projected stock, after that day's forecast demand and before that day's planned receipts, reaches 0 or below on any day from D+1 to D+(lead time + 2). There is no severity.

Why:
- The horizon is how long a new replenishment order takes to arrive (the depot's lead time), plus a 2-day buffer. A product that will run out before a new order could arrive needs attention today.
- Each future day uses the recent average daily demand, the only demand rate defined for the project.
- The check uses the stock before that day's receipts, because a planned receipt is not guaranteed: if the stock would run out during the day before an expected delivery arrives, that is a risk.
- Days of cover is not used for this rule, because it ignores the lead time and the dates of planned receipts.
- It is a watch list, not a confirmed stockout or a prediction that one will happen.

Example (30 November 2026): D06 Surat, Shampoo 340ml. Closing stock is 43 and average daily demand is 9.36. D06's lead time is 3 days, so the horizon is 5 days. With no planned receipts counted, the projected stock falls to 33.64, 24.29, 14.93, 5.57 and then −3.79 on 2026-12-05, so the row is **Stockout Risk** with a projected stockout date of 2026-12-05. Its purchase order PO001649 (due today, not yet received) is overdue/unconfirmed and is not counted.

### 5.4 Overstock

Rule: days of cover > 30. Exactly 30 is not Overstock.

| Severity | Days of cover |
|---|---|
| Low | more than 30, up to 45 |
| Medium | more than 45, up to 60 |
| High | more than 60 |

Why: days of cover compares the stock on hand with how fast that product actually sells at that depot, so the same rule works for fast and slow products. 30 days is an initial planning assumption, not a company target. Target and excess stock (the stock above 30 days of demand) are shown as supporting numbers; the status uses days of cover only. Cover as a percentage of the stated shelf life is shown beside it.

The severity limits are around 1.5 and 2 months of stock: beyond 45 days the extra stock is clearly more than one replenishment cycle, and beyond 60 days it ties up cash and storage space for two months. These are initial assumptions to be tuned with the business.

Example (30 November 2026): D05 Ahmedabad, Shampoo 340ml. Closing stock is 945 and average daily demand is 13.43, so days of cover is 70.4: **Overstock**, High. The 30-day target is 402.86, so 542.14 units are above target. Cover is 9.6% of the 730-day stated shelf life, so there is no shelf-life exposure.

### 5.5 Healthy / Normal

Rule: there is no stockout, the projected stock stays above 0 for the whole risk horizon, and days of cover is 30 or less. There is no severity.

Why: a row is called **Healthy / Normal** only when every check could be run and none found a problem. If a check cannot be run, the row is **Not Assessable** instead, so missing data never looks healthy.

Example (30 November 2026): D01 Mumbai, Wheat Flour 5kg. Closing stock is 933, unmet demand is 0 and average daily demand is 64.5, so the projected stock stays above 0 for the 5-day horizon and days of cover is 14.5: **Healthy / Normal**. 145 of the 160 rows are Healthy / Normal on 30 November.

### 5.6 Not Assessable

Rule: the data on D is not enough for a reliable status. This happens when:
- there are conflicting inventory rows for the same date, depot and SKU (they are never added together, and neither is picked);
- it cannot be decided whether there is a stockout: the depot has no inventory row for that SKU on D, or closing stock or unmet demand is unknown and the known value does not show a stockout (for example, closing stock above 0 but unmet demand unknown);
- average daily demand is unknown because there is too little demand history (fewer than 10 recorded days in the last 14 and fewer than 20 in the last 30);
- average daily demand is 0 while closing stock is above 0, so days of cover cannot be calculated.

Why: guessing would be worse than saying the data is not enough. Filling a gap with zero would turn a missing row into a false stockout, and skipping a check would make a row look healthy without proof. The row's reason sentence names the exact missing input.

There are no Not Assessable rows on 30 November 2026. Two real cases from other dates:

- Historical example (21 September 2026, not 30 November): D07 Indore has no inventory rows at all on 21 and 22 September. On 21 September, D07 Wheat Flour 5kg is **Not Assessable** with the reason "there is no inventory row for 2026-09-21, so stockout cannot be determined" and the warning "Missing inventory record". The same applies to all 20 D07 SKUs on both days, and D07's depot capacity is shown as incomplete. The missing rows are not filled with zero.
- From 1 to 9 June 2026, every row is **Not Assessable** because fewer than 10 days of demand history exist. From 10 June the 14-day window has enough data.

### 5.7 Supporting measures and formulas

<details>
<summary>Supporting measures and formulas</summary>

| Measure | How it is calculated |
|---|---|
| Average daily demand | The average of `units_demanded` over the last 14 days (D−13 to D) if at least 10 of those days have a recorded value; otherwise over the last 30 days (D−29 to D) if at least 20 do; otherwise unknown. A missing row is skipped, not counted as 0; a recorded 0 counts. |
| Unmet demand | `max(0, units demanded − units sold)` on D. The unmet-demand rate (unmet ÷ demanded × 100) is shown as evidence only. |
| Days of cover | `closing stock ÷ average daily demand`. Unknown when average daily demand is 0 or unknown; never treated as unlimited. |
| Target stock and excess stock | Target = `average daily demand × 30`. Excess = `max(0, closing stock − target)`. Both unknown when days of cover is unknown. |
| Cover as % of shelf life | `days of cover ÷ stated shelf life × 100`. Above 100% the row is marked "Potential shelf-life exposure". |
| Risk horizon | The depot's replenishment lead time + 2 days: 4 days for D02, 5 for D01, D03, D05 and D06, 6 for D04, D07 and D08. |
| Projected stock | For each day from D+1 to D+horizon: stock before receipts = previous day's stock − average daily demand; end-of-day stock = stock before receipts + planned receipts due that day. |
| Purchase orders as of D | Placed after D: ignored. Arrived on or before D: already inside closing stock. Expected after D and not arrived: planned receipt, used in the projection but not guaranteed. Expected on or before D and not arrived: overdue/unconfirmed, not counted as stock or as a receipt, and labelled "Due today", "Late 1-2 days" or "Late more than 2 days". |

</details>

### 5.8 Why storage capacity and shelf life do not set the status

The brief asks whether storage capacity and shelf life should matter. Both are shown, but neither changes a status:

- Storage capacity: the depot's utilisation (known closing stock across all 20 SKUs ÷ storage capacity) is shown as context in a "Depot capacity (context only)" panel. Capacity is a single limit shared by all 20 products, so it cannot say which product is the problem; and there are no agreed warning levels for utilisation. Utilisation is shown only when all 20 SKUs at the depot have a known closing stock; otherwise the depot is marked incomplete and no percentage is shown.
- Shelf life: the data gives each product's stated shelf life, but no batch age or expiry date, so the app cannot know how much life the stock has left. It therefore shows cover as a percentage of stated shelf life and marks "Potential shelf-life exposure" only when the cover is longer than the whole shelf life (above 100%). It never says stock has expired.

### 5.9 Initial planning assumptions

These values are initial planning assumptions, not company targets. Each is a named constant in `backend/app/config.py`, so it can be changed in one place:

| Assumption | Value |
|---|---|
| Demand window | 14 days with at least 10 recorded days; otherwise 30 days with at least 20 |
| Overstock threshold and target stock | 30 days of cover |
| Overstock severity limits | 45 and 60 days |
| Risk buffer added to the lead time | 2 days |
| Shelf-life exposure | cover above 100% of stated shelf life |

---

## 6. How the agent works

### 6.1 What the brief asks for

The brief describes the goal as "an AI agent that checks the network every day, flags problems early and explains them clearly", and asks the application to:

> 1. Detects depot-SKU combinations that are stocked out, at risk of a stockout, or overstocked.
> 2. Flags each one with a status, a severity and the numbers behind it.
> 3. Summarises the day's situation in plain English for a planner, using an LLM.

It also asks for at least one endpoint that returns "the flags for a given date" and one that returns "the AI summary for a given date". In this project those are `GET /api/analysis` and `GET /api/summary`.

### 6.2 The design: Python decides, Gemini explains

The agent has two parts with separate jobs:

- Detect and flag: a deterministic Python rules engine calculates every number and decides every status and severity, using the definitions in section 5. It also writes a one-sentence reason for each row.
- Summarise: one Gemini request turns those finished results into a short briefing for a planner. Gemini does not calculate, classify, choose actions or call tools.

This is a deliberate choice:

- Auditable numbers: every status can be traced to a rule and the numbers in its reason sentence, and the same input always gives the same result.
- No invented figures: Gemini only sees results Python has already calculated, and its reply is checked before it is shown (section 6.5). A reply that uses a number or date it was not given is rejected.
- Works without a key: if Gemini is unavailable, the analysis is unaffected and a rule-based Python summary is shown instead.
- Gemini cannot change a status or severity, and the frontend never calls Gemini or sees the key.

The app does not use Gemini tool calling or function calling, and Gemini does not decide which step to run next. Every step runs in a fixed order in Python.

### 6.3 Flow for one date

```
data/*.csv ──► Python engine ──────────► FastAPI ──────────► React page
 (read once,    clean, calculate,         /api/analysis       status cards, table,
  read-only)    classify, write reasons   /api/summary        row details, summary,
                                          /api/transfers      transfers
                                               │
                                   /api/summary only:
                                               ▼
                          compact copy of the Python results
                                               │
                                               ▼
                                     Gemini (one request)
                                               │
                                               ▼
                                         output check
                                     ┌─────────┴─────────┐
                                  passed           failed / unavailable
                                     ▼                   ▼
                               AI summary      "AI summary unavailable."
                                                 + rule-based summary
```

1. At startup, the backend loads and checks the five CSV files once and cleans the data in memory (section 8).
2. When you pick a date, the page requests the analysis, the summary and the transfer suggestions separately, so a slow or failed summary never holds up the table.
3. `/api/analysis` runs the Python engine for that date and returns all 160 rows.
4. `/api/summary` runs the same engine, sends a compact copy of the results to Gemini, checks the reply and returns it, or the rule-based summary if Gemini is unavailable.

### 6.4 What Gemini receives and is told

What is sent (built in `backend/app/gemini_client.py`):
- the date, the status counts, the data-quality figures and each depot's capacity status and utilisation;
- at most 30 rows that are not Healthy / Normal, most serious first: Stockout Critical, Stockout High, Stockout Risk, Overstock High, Medium and Low, then Not Assessable;
- for each row: depot, city, product, status, severity, the key numbers (rounded as in the reason sentence), the projected stockout date, overdue orders, the Python reason and any data-quality warnings;
- how many flagged rows were left out. On 30 November all 15 flagged rows fit. On 1 June, 30 of the 160 Not Assessable rows are sent and 130 are counted as left out.

No raw CSV data is sent.

What Gemini is told: write plain sentences for a planner, in this order:

1. The status counts.
2. Each stockout, with its unmet demand and any overdue order.
3. All Stockout Risk rows in one watch-list sentence with their projected stockout dates, followed by "Planned receipts are not guaranteed."
4. Each overstock row with its days of cover.
5. One sentence naming the depots with the highest and lowest utilisation, and any depot whose capacity data is incomplete.
6. Data quality, only if a row on that date is missing, reconstructed or conflicting.
7. How many flagged rows were left out, if any.

It must:
- use only facts and numbers in the data, copied exactly, with dates as YYYY-MM-DD;
- not calculate new numbers, and not change any status or severity;
- describe overdue orders as "due today, not yet received" or "N days late", say that overdue or unconfirmed orders are not counted as stock, and never describe an order as "in transit" or "stuck";
- not suggest transfers, quantities or other actions the data does not contain;
- use no field names, tables, headings or bullet points, and aim for about 220 words, never more than 250.

Request settings: temperature 0.2, at most 2,048 output tokens, a 30-second timeout, and no automatic retry.

### 6.5 Output check

Before a reply is shown, the backend rejects it if:
- it has more than 250 words;
- it contains "in transit" or "stuck";
- any word contains an underscore (a sign of a field name such as `projected_stockout_date`);
- it contains a date that was not in the data sent;
- it contains a number that was not in the data sent;
- Gemini did not finish the reply normally (for example, it was cut off at the output limit).

The backend terminal logs the exact reason, for example `AI summary unavailable for 2026-11-30: rejected: 253 words, more than the limit of 250`.

### 6.6 Rule-based fallback and cache

If anything goes wrong (no key or model, network error, HTTP error such as a quota limit, timeout, or a rejected reply), `/api/summary` still answers normally with `ai_status` set to `unavailable`. The page shows "AI summary unavailable." and the rule-based summary, which Python writes from the same results: the status counts, then each Stockout, Stockout Risk and Overstock row with its reason sentence. It is labelled "Rule-based summary (generated by Python, not AI)". The table, cards and transfer suggestions are not affected.

Every `/api/summary` response includes the rule-based summary, even when the AI summary succeeds; the page shows it only when the AI summary is unavailable.

A successful AI summary is kept in memory for that date and model while the backend runs, so returning to a date does not call Gemini again. Failures are not kept: the next request for that date tries Gemini again. Restarting the backend clears the cache.

### 6.7 API endpoints

All endpoints use GET. The backend serves them at `http://127.0.0.1:8000`, and interactive documentation is at `/docs`.

| Endpoint | Returns |
|---|---|
| `/api/health` | Load status and data-quality totals |
| `/api/metadata` | Date range, depots, SKUs and the thresholds in use |
| `/api/analysis?date=YYYY-MM-DD` | All 160 depot-SKU rows for that date: status, severity, numbers, projection, purchase orders, reason and warnings, plus status counts, depot capacity and data-quality figures |
| `/api/summary?date=YYYY-MM-DD` | `ai_summary`, `ai_status` (`ok` or `unavailable`), `fallback_summary` and `model` |
| `/api/transfers?date=YYYY-MM-DD` | Transfer suggestions (stretch goal, section 7) |

A missing, badly formatted or out-of-range date returns HTTP 400 with a message saying what is wrong.

---

## 7. Transfer suggestions (stretch goal)

The brief's stretch goal is to recommend stock transfers from overstocked depots to depots that need the product: what to move, how much, from where to where, and why, taking transfer cost and lead time into account. The design documents set no rules for transfers, so every rule below is an initial assumption chosen for this project. The suggestions are for planner review only: they are calculated by Python (Gemini is not involved) and they do not change any status or number in the analysis.

| # | Initial assumption |
|---|---|
| T1 | Donor: the same SKU in **Overstock** at another depot. It gives only its excess stock (above its 30-day target), so it keeps 30 days of cover. |
| T2 | Receiver: a **Stockout** or **Stockout Risk** row. |
| T3 | Need: the receiver's 30-day target (average daily demand × 30) minus its closing stock. |
| T4 | Whole cases only, rounded down (`case_size` in `skus.csv`). Less than one case means no suggestion. |
| T5 | Order: the most urgent receiver first (Stockout Critical, then Stockout High, then Stockout Risk by earliest projected stockout date), then the fastest route, then the cheapest. A donor serves the next receiver from what it has left. |
| T6 | Timing: arrival = date + transfer lead time. Every suggestion is shown with a label: "Arrives on or before the projected stockout date", "Arrives after the projected stockout date" or "Receiver already in stockout". |
| T7 | Planned receipts at the receiver are not counted, because they are not guaranteed, but any due within the risk horizon are named in the reason. Overdue or unconfirmed orders are not counted as stock. |
| T8 | Gemini is not involved, and the AI summary does not mention transfers. |

Cost = quantity × the route's transfer cost per unit. Depot capacity is context only, so it never blocks or ranks a transfer. Shelf life and unit cost are not used.

What the data shows (from `python scripts/transfer_candidates.py`, run in `backend/`):

- From 2026-06-10 to 2026-11-30 (174 dates), 44 dates have at least one Stockout or Stockout Risk row whose SKU is in Overstock at another depot: 86 such rows in total.
- The assumptions turn these into 73 suggestions on 41 dates. The difference comes from donors that run out and from amounts below one case.
- The 56 routes have lead times of 1 to 3 days and cost 3.38 to 12.47 INR per unit.

On 30 November 2026: 11 Stockout or Stockout Risk rows, 3 with a same-SKU donor, and 3 suggestions:

| # | Transfer | Quantity | Lead time, arrival | Timing | Cost |
|---|---|---|---|---|---|
| 1 | S017 Milk Powder 500g: D02 Pune → D03 Nashik | 120 units (5 cases of 24) | 1 day, 2026-12-01 | Receiver already in stockout | 488.40 INR |
| 2 | S013 Shampoo 340ml: D05 Ahmedabad → D06 Surat | 216 units (9 cases of 24) | 1 day, 2026-12-01 | Arrives on or before the projected stockout date (2026-12-05) | 1,023.84 INR |
| 3 | S013 Shampoo 340ml: D05 Ahmedabad → D04 Nagpur | 288 units (12 cases of 24) | 3 days, 2026-12-03 | Arrives on or before the projected stockout date (2026-12-05) | 3,591.36 INR |

- D06 is served before D04 because both are projected to run out on 2026-12-05 and D06's route is faster.
- D05 keeps 38.14 units above its 30-day target after both transfers.
- The D03 suggestion names planned receipt PO000834 (96 units, expected 2026-12-01) as not guaranteed and not counted.

The page shows these in a separate "Suggested transfers (stretch goal)" panel below the table, with a note that they are for planner review only and based on initial assumptions.

---

## 8. Data-quality issues

The data covers 1 June to 30 November 2026: 183 days × 8 depots × 20 SKUs = 29,280 expected inventory rows. Every count below is produced by the app's own cleaning code and recounted independently from the raw CSV files with plain pandas; each pair matches. To reproduce them, run this from `backend/` with the virtual environment active:

```bash
python scripts/data_quality_report.py
```

It prints each count from both sources with OK or MISMATCH, and ends with an error code if any pair differs.

| Issue | Found | How it is handled |
|---|---|---|
| Exact duplicate inventory rows | 15 rows on 14 dates (29,255 rows in the file; 29,240 after removal). One is on 30 November (D06, S003). | One copy is kept; the extra copies are removed and counted. |
| Conflicting rows: same date, depot and SKU with different values | 0 | Would be reported and made **Not Assessable** for that date. The rows are never added together and neither is picked. |
| Blank closing stock | 58 rows, none on 30 November | Rebuilt as opening stock + units received − units sold, and labelled "reconstructed" so it is never shown as observed. All 58 rows had those three values, and all 58 rebuilt values equal the next day's opening stock. Example: D05, S006 on 2026-09-15 is rebuilt as 295. |
| Closing stock that does not equal opening + received − sold | 0 | Would add a warning to the row; the recorded value is never overwritten. |
| Missing inventory rows | 40: D07 Indore, all 20 SKUs, on 2026-09-21 and 2026-09-22 | Not filled with zero. Those rows are **Not Assessable** with a "Missing inventory record" warning, and D07's capacity is shown as incomplete on those days (see section 5.6). |
| Blank opening stock, units received, units demanded or units sold | 0 | Would stay unknown, never zero. |
| Units sold above units demanded; negative values | 0; 0 | — |
| Recorded demand of 0 | 46 rows | Kept as real observations in the demand average. |
| Purchase orders without an actual arrival date | 61 of 2,318 orders | Treated by date as of the selected day: on 30 November, 51 are planned receipts (expected after 30 November) and 10 are overdue/unconfirmed. |
| Orders that arrived later than expected | 724 of the 2,257 orders with an arrival date; none arrived early | Only what was known on the selected day is used (see below). |
| Transfer table | 56 routes | Checked that every ordered pair of different depots appears exactly once and no depot is paired with itself: no problems found. |
| Unknown depot or SKU IDs, missing columns, unreadable dates or numbers | none in this data | Startup stops with an error naming the file and the problem, instead of analysing bad data. |

No future information is used. For a selected day D:
- only inventory rows dated on or before D are read;
- a purchase order placed after D is ignored;
- an arrival date after D is treated as not yet known, so the order counts as planned (expected date still ahead) or overdue (expected date passed), never as arrived.

Example: purchase order PO001946 (D07, S014, expected 2026-09-21, arrived 2026-09-22) is a planned receipt on 20 September, overdue on 21 September and arrived on 22 September. Its later arrival never changes the result for an earlier day. Leakage tests rerun past dates on data cut off at that date and check that the results are identical.

The five CSV files are opened read-only and never changed; a test checks that their contents are byte-identical before and after loading.

---

## 9. Assumptions, limitations and improvements

### 9.1 Assumptions

- The planning values in [section 5.9](#59-initial-planning-assumptions) (demand window, 30-day overstock threshold, 45 and 60-day severity limits, 2-day risk buffer) are initial assumptions, not company targets.
- The transfer rules T1 to T8 in [section 7](#7-transfer-suggestions-stretch-goal) are initial assumptions.
- The analysis is at the end of the selected day; that day's own row is included.
- Future demand on each projected day equals the recent average daily demand.
- A planned receipt is placed on its expected arrival date in the projection, but it is not guaranteed and is never counted as available stock.
- Missing is not zero: a missing row or blank value stays unknown.
- A reconstructed closing stock is used like an observed one, but it is labelled and counted separately.
- A recorded demand of 0 is a real observation.

### 9.2 Limitations

- On demand only: the check runs when a date is selected; it is not scheduled.
- AI summary availability: the AI summary needs an API key, a network connection and free-tier quota. Each reply must also pass the output check. During testing on 9 December 2026, one live reply for 30 November was rejected because it had 253 words, over the 250-word limit; the page showed "AI summary unavailable." and the rule-based summary for that request. The rule-based summary is always available.
- The output check confirms that every number and date in the AI summary was in the data, and blocks forbidden wording and field names. It does not check that the summary is complete or that each number is attached to the right row. The table always shows every row.
- At most 30 flagged rows are sent to Gemini. This matters only on days with more than 30 flagged rows, such as 1 to 9 June; Gemini is then told how many rows were left out and asked to say so.
- The demand forecast is a flat recent average, with no weekday pattern, trend or seasonality. Stockout Risk is a watch list, not a forecast that a stockout will happen.
- 1 to 9 June cannot be assessed: there is too little demand history, so all 160 rows are **Not Assessable**.
- The data has no shipment status. Overdue orders are labelled only by how late they are and are never described as in transit.
- Expected arrival dates have no change history. If one was edited later, the earlier value is unknown.
- Shelf life is the stated shelf life of the product, not the remaining life of the stock, because there is no batch age or expiry date.
- Depot capacity is context only and has no warning levels.
- Not implemented by decision: "consecutive days out" (always `null` in the API), and a separate warning code for a stockout whose unmet demand is unknown (the reason sentence says "Unmet demand is not available for this date.").
- Transfer suggestions use simple initial assumptions: one SKU at a time, most urgent receiver first, for the selected day only. They ignore depot capacity, shelf life and the value of lost sales.
- The CSV files are read once at startup; restart the backend to pick up changed files.
- This is a local, single-user setup: fixed ports, no login, and an AI summary cache that is lost on restart. It was tested on macOS only.

### 9.3 Improvements, in priority order

1. Daily scheduled run: run the analysis automatically each evening (for example with a cron job), save the results and alert planners to new stockouts, because the brief asks for a check every day without anyone opening the page.
2. More reliable AI summary: retry once with a shorter target when a reply is rejected, and check that every flagged row is mentioned, so the AI summary is available and complete more often.
3. Tune the planning assumptions with the business and test them on the six months of history, because the 30, 45 and 60-day limits and the 2-day buffer are starting values.
4. Better demand forecast, with weekday patterns and trend, because a flat average reacts slowly to changes in demand.
5. Realistic lead times from supplier history, because 724 of the 2,257 arrived orders (about one in three) came later than expected.
6. Transfer optimisation across all depots and SKUs that weighs transfer cost against the cost of lost sales, instead of the simple most-urgent-first rule.
7. Smaller items: a severity scale for Stockout Risk, consecutive days out for stockouts, batch age or expiry data for real shelf-life risk, and deployment readiness (configurable ports, login, persistent cache, Windows testing).

---

## 10. Example output (30 November 2026)

### 10.1 Saved files

| File | Contents |
|---|---|
| [`examples/analysis_2026-11-30.json`](examples/analysis_2026-11-30.json) | The full `/api/analysis` response: all 160 rows |
| [`examples/summary_2026-11-30.json`](examples/summary_2026-11-30.json) | The `/api/summary` response: the AI summary and the rule-based summary |
| [`examples/flags_and_summary_2026-11-30.md`](examples/flags_and_summary_2026-11-30.md) | A readable version: status counts, the 15 flagged rows with their reasons, the AI summary and the rule-based summary |
| [`examples/transfers_2026-11-30.json`](examples/transfers_2026-11-30.json) | The `/api/transfers` response (stretch goal) |

### 10.2 Screenshots

![Row details for a flagged depot-SKU, 30 Nov 2026](docs/screenshots/row_detail_2026-11-30.png)

![Suggested transfers panel, 30 Nov 2026](docs/screenshots/transfers_2026-11-30.png)

The dashboard screenshot is at the top of this README.

### 10.3 Flags on 30 November 2026

Status counts: **Stockout** 4, **Stockout Risk** 7, **Overstock** 4, **Healthy / Normal** 145, **Not Assessable** 0.

| Depot | Product | Status | Severity | Key figure | Overdue order |
|---|---|---|---|---|---|
| D01 Mumbai | S004 Sunflower Oil 1L | Stockout | Critical | 50 units unmet | PO000059, 22 days late |
| D01 Mumbai | S009 Potato Chips 150g | Stockout | Critical | 52 units unmet | PO000135, 4 days late |
| D02 Pune | S020 Fruit Juice 1L | Stockout | Critical | 33 units unmet | PO000592, 8 days late |
| D03 Nashik | S017 Milk Powder 500g | Stockout | Critical | 6 units unmet | none (planned receipt PO000834, 96 units, expected 2026-12-01, not guaranteed) |
| D01 Mumbai | S005 Sugar 1kg | Stockout Risk | — | projected to run out 2026-12-04 | PO000074, due today |
| D01 Mumbai | S012 Bath Soap 4-pack | Stockout Risk | — | projected to run out 2026-12-03 | PO000181, due today |
| D04 Nagpur | S013 Shampoo 340ml | Stockout Risk | — | projected to run out 2026-12-05 | PO001061, 1 day late |
| D05 Ahmedabad | S009 Potato Chips 150g | Stockout Risk | — | projected to run out 2026-12-04 | PO001298, 1 day late |
| D06 Surat | S005 Sugar 1kg | Stockout Risk | — | projected to run out 2026-12-03 | PO001534, due today |
| D06 Surat | S013 Shampoo 340ml | Stockout Risk | — | projected to run out 2026-12-05 | PO001649, due today |
| D08 Bhopal | S014 Detergent Powder 1kg | Stockout Risk | — | projected to run out 2026-12-03 | PO002241, 1 day late |
| D05 Ahmedabad | S013 Shampoo 340ml | Overstock | High | 70.4 days of cover | — |
| D02 Pune | S017 Milk Powder 500g | Overstock | Low | 40.9 days of cover | — |
| D03 Nashik | S018 Ghee 1L | Overstock | Low | 35.8 days of cover | — |
| D06 Surat | S016 Floor Cleaner 1L | Overstock | Low | 30.1 days of cover | — |

What the data shows:
- All 10 overdue or unconfirmed orders on 30 November belong to flagged rows. Three of the four stockouts have a late order (22, 8 and 4 days late), and every Stockout Risk row has an order that is due today or 1 day late. Because unconfirmed orders are not counted as stock, these rows are on the watch list.
- Shampoo 340ml (S013) is overstocked at D05 Ahmedabad while it is at risk at D04 Nagpur and D06 Surat; Milk Powder 500g (S017) is overstocked at D02 Pune while D03 Nashik is out of stock. These are the three transfer suggestions in section 7.
- Every depot has complete data, with utilisation from 32.9% (D04 Nagpur) to 59.7% (D02 Pune).

### 10.4 AI summary for 30 November 2026

Written by Gemini (`gemini-3.5-flash-lite`) from the Python results; 237 words; it passed the output check:

> Status counts are 4 Stockout, 7 Stockout Risk, 4 Overstock, 145 Healthy / Normal, and 0 Not Assessable. Stockouts are D01 Mumbai, Sunflower Oil 1L with 50 unmet demand and overdue order (PO000059, 22 days late); D01 Mumbai, Potato Chips 150g with 52 unmet demand and overdue order (PO000135, 4 days late); D02 Pune, Fruit Juice 1L with 33 unmet demand and overdue order (PO000592, 8 days late); D03 Nashik, Milk Powder 500g with 6 unmet demand and no overdue order. Overdue or unconfirmed orders are not counted as stock. Watch list (projected to run out, not confirmed): D01 Mumbai Sugar 1kg 2026-12-04 (PO000074, due today, not yet received); D01 Mumbai Bath Soap 4-pack 2026-12-03 (PO000181, due today, not yet received); D04 Nagpur Shampoo 340ml 2026-12-05 (PO001061, 1 day late); D05 Ahmedabad Potato Chips 150g 2026-12-04 (PO001298, 1 day late); D06 Surat Sugar 1kg 2026-12-03 (PO001534, due today, not yet received); D06 Surat Shampoo 340ml 2026-12-05 (PO001649, due today, not yet received); D08 Bhopal Detergent Powder 1kg 2026-12-03 (PO002241, 1 day late). Planned receipts are not guaranteed. Overstock items are D05 Ahmedabad Shampoo 340ml with 70.4 days of cover; D02 Pune Milk Powder 500g with 40.9 days of cover; D03 Nashik Ghee 1L with 35.8 days of cover; D06 Surat Floor Cleaner 1L with 30.1 days of cover. All 8 depots have complete data; utilisation is highest at D02 Pune 59.7% and lowest at D04 Nagpur 32.9%.

The rule-based summary for the same day is in `examples/flags_and_summary_2026-11-30.md`.

### 10.5 Producing the files again

Run from `backend/` with the virtual environment active:

```bash
python scripts/save_example.py                     # all four files for 30 November, into examples/
python scripts/save_example.py --transfers-only    # only the transfers file; no Gemini call
python scripts/save_example.py --date 2026-09-21 --out <folder>   # another date or folder
```

Running save_example.py without --out overwrites the saved files in examples/. Use --out <folder> to write somewhere else.

The script uses the same code as the API. With a key in `backend/.env`, the full run makes one Gemini call; without one, it saves the rule-based summary instead. A new AI summary will be worded differently from the one above.

---

## 11. Testing

Backend, from `backend/` with the virtual environment active:

```bash
python -m pytest -q
```

Frontend, from `frontend/`:

```bash
npm test
npm run build      # checks that the production build succeeds
```

Results at the time of writing: 390 backend tests and 41 frontend tests, all passing.

| Area | What is tested | Tests |
|---|---|---|
| Loading and cleaning | column, ID, date and number checks; duplicate, conflict, reconstruction and missing-row counts; the CSV files unchanged after loading | 36 |
| Calculations | demand window and fallback, unmet demand, days of cover, target and excess, shelf-life ratio, purchase-order timing and labels, projection | 77 |
| Classification and results | every status and severity boundary, the order of checks, reason sentences, warnings, depot capacity | 102 |
| No future data | past dates rerun on data cut off at that date give identical results | 35 |
| API | every endpoint, exact responses, HTTP 400 for bad dates, a slow summary not blocking the analysis, the AI summary cache, CORS | 72 |
| Gemini and summaries | payload order and cap, prompt rules, error handling, every output-check rule, the rule-based summary | 46 |
| Transfers | each assumption on made-up data, the 30 November results worked out by hand, no future data | 22 |
| Frontend (Vitest) | the API client, table filters and sorting, number and label formatting | 41 |

No test contacts Google: a test fixture removes the API key and blocks every network call, so the tests run offline and never use quota.

---

## 12. AI tools used

AI coding tools (Claude Code) were used to help build this project and write this README; I reviewed all of the work and can explain every part of it.

---

## 13. Design references

- [`PROBLEM_STATEMENT.md`](PROBLEM_STATEMENT.md): the task brief.
- [`blueprint.md`](blueprint.md): the main design document: architecture, data handling, calculations, statuses, API, Gemini and testing.
- [`IMPLEMENTATION_LOG_PHASES_1_2.md`](IMPLEMENTATION_LOG_PHASES_1_2.md) and [`IMPLEMENTATION_LOG_PHASE_3.md`](IMPLEMENTATION_LOG_PHASE_3.md): build logs with the decisions approved in each phase.
- [`backend/app/config.py`](backend/app/config.py): every threshold and setting, with comments recording the later decisions (Gemini settings and the transfer assumptions T1 to T8).

Some code comments and one note in the app refer to a "Final Decision Reference". That was an internal planning document; its decisions are recorded in blueprint.md and in this README.
