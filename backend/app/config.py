"""Shared project settings and named constants for Phases 1 to 7.

  * Phase 1: data folder, file names, required columns, closing-stock source labels.
  * Phase 2: demand windows, overstock cover days, shelf-life threshold,
    purchase-order buckets and overdue labels.
  * Phase 3: risk buffer, overstock severity limits, status and severity names.
  * Phase 4: data-quality warning codes, capacity status labels, allowed React
    (CORS) origins and the AI summary status label.
  * Phase 6: Gemini settings (row cap, timeout, output limit) and loading of
    backend/.env. The API key itself is read only when a summary is requested.
  * Phase 7: transfer-suggestion labels (stretch goal, initial assumptions).

These are planning assumptions kept in one place, not request parameters.
Later phases add their own settings here when they need them.
"""

from pathlib import Path

from dotenv import load_dotenv

# backend/app/config.py -> project root is two folders up from backend/app
PROJECT_ROOT = Path(__file__).resolve().parents[2]

# The original CSVs live here. They are only ever read, never written.
DATA_DIR = PROJECT_ROOT / "data"

INVENTORY_FILE = "daily_inventory.csv"
PURCHASE_ORDERS_FILE = "purchase_orders.csv"
DEPOTS_FILE = "depots.csv"
SKUS_FILE = "skus.csv"
TRANSFERS_FILE = "depot_transfers.csv"

# Columns each file must contain. A missing column stops startup.
INVENTORY_COLUMNS = [
    "date",
    "depot_id",
    "sku_id",
    "opening_stock",
    "units_received",
    "units_demanded",
    "units_sold",
    "closing_stock",
]
PURCHASE_ORDER_COLUMNS = [
    "po_id",
    "depot_id",
    "sku_id",
    "order_date",
    "expected_arrival_date",
    "actual_arrival_date",
    "quantity",
]
DEPOT_COLUMNS = [
    "depot_id",
    "city",
    "region",
    "storage_capacity_units",
    "replenishment_lead_time_days",
]
SKU_COLUMNS = [
    "sku_id",
    "sku_name",
    "category",
    "unit_cost_inr",
    "shelf_life_days",
    "case_size",
]
TRANSFER_COLUMNS = [
    "from_depot_id",
    "to_depot_id",
    "distance_km",
    "transfer_cost_per_unit_inr",
    "transfer_lead_time_days",
]

# Inventory quantity columns. Blanks stay blank (unknown), never zero.
INVENTORY_QUANTITY_COLUMNS = [
    "opening_stock",
    "units_received",
    "units_demanded",
    "units_sold",
    "closing_stock",
]

# Values used in the closing_source column.
CLOSING_OBSERVED = "observed"
CLOSING_RECONSTRUCTED = "reconstructed"
CLOSING_UNAVAILABLE = "unavailable"
# Used later by the analysis for a date-depot-SKU with no inventory row.
CLOSING_MISSING_RECORD = "missing_record"

# ---------------------------------------------------------------------------
# Phase 2: demand window (blueprint section D, decision reference section 4)
# These are initial planning assumptions, not company targets.
# ---------------------------------------------------------------------------
PRIMARY_WINDOW_DAYS = 14
PRIMARY_MIN_OBSERVATIONS = 10
FALLBACK_WINDOW_DAYS = 30
FALLBACK_MIN_OBSERVATIONS = 20

# Overstock cover threshold in days. Also the multiplier in
# target stock = average daily demand x 30 (decision reference section 7).
OVERSTOCK_COVER_DAYS = 30

# Shelf-life exposure triggers only ABOVE this percentage (not equal to it).
SHELF_LIFE_EXPOSURE_PCT = 100

# ---------------------------------------------------------------------------
# Phase 2: purchase-order buckets as of the analysis date (blueprint section E)
# ---------------------------------------------------------------------------
PO_ARRIVED = "arrived"
PO_PLANNED = "planned_incoming"
PO_OVERDUE = "overdue_unconfirmed"

# Overdue labels, worded exactly as in the decision reference.
OVERDUE_DUE_TODAY = "Due today"
OVERDUE_LATE_SHORT = "Late 1-2 days"
OVERDUE_LATE_LONG = "Late more than 2 days"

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

# ---------------------------------------------------------------------------
# Phase 4: full result, API (blueprint D, G; decisions P4-1 to P4-9)
# ---------------------------------------------------------------------------
# Per-row data-quality warning codes (P4-4).
WARN_MISSING_RECORD = "missing_inventory_record"
WARN_RECONSTRUCTED = "reconstructed_closing_stock"
WARN_CLOSING_UNAVAILABLE = "closing_stock_unavailable"
WARN_CONFLICT = "conflicting_inventory_rows"
WARN_IDENTITY_MISMATCH = "closing_stock_identity_mismatch"

# Depot capacity status (context only; no 80/90/100% bands).
CAPACITY_COMPLETE = "complete"
CAPACITY_INCOMPLETE = "incomplete"

# The local React development addresses allowed to call the API (P4-9).
CORS_ORIGINS = ["http://localhost:5173", "http://127.0.0.1:5173"]

# /api/summary status labels (P4-1 B; Phase 6).
AI_STATUS_OK = "ok"
AI_STATUS_UNAVAILABLE = "unavailable"

# ---------------------------------------------------------------------------
# Phase 6: Gemini summary (blueprint I; decisions P6-1 to P6-9)
# ---------------------------------------------------------------------------
# backend/.env holds GEMINI_API_KEY and GEMINI_MODEL. It is in .gitignore and
# is loaded once here; values already set in the shell are not overwritten.
# If the file does not exist, nothing happens and the summary is unavailable.
ENV_FILE = PROJECT_ROOT / "backend" / ".env"
load_dotenv(ENV_FILE, override=False)

ENV_GEMINI_API_KEY = "GEMINI_API_KEY"
ENV_GEMINI_MODEL = "GEMINI_MODEL"

GEMINI_API_BASE = "https://generativelanguage.googleapis.com/v1beta"

# At most this many non-Healthy rows are sent to Gemini (N, P6-3). The rest
# are counted in rows_omitted.
GEMINI_MAX_ROWS = 30

GEMINI_TIMEOUT_SECONDS = 30
GEMINI_TEMPERATURE = 0.2
# Hard cap on the reply length, on top of the ~250-word instruction. Some
# models count internal "thinking" tokens against this limit, so it is set
# above 250 words; a reply cut off by the limit is rejected, not shown.
GEMINI_MAX_OUTPUT_TOKENS = 2048
# The prompt asks for about GEMINI_TARGET_WORDS; the output check rejects a reply
# longer than GEMINI_MAX_WORDS (words = whitespace-separated tokens).
GEMINI_TARGET_WORDS = 220
GEMINI_MAX_WORDS = 250

# ---------------------------------------------------------------------------
# Phase 7: transfer suggestions (stretch goal; decisions T1-T8)
# ---------------------------------------------------------------------------
# These rules are NEW INITIAL ASSUMPTIONS. The Decision Reference defines no
# transfer quantities, donors, receivers, cost or lead-time rules (§1, §12).
#   T1 donor: same SKU in Overstock at another depot; gives at most its excess
#      stock, so it keeps its 30-day target.
#   T2 receiver: Stockout or Stockout Risk.
#   T3 need: receiver's 30-day target minus its closing stock.
#   T4 whole cases only, rounded down; less than one case means no transfer.
#   T5 most urgent receiver first (Critical, High, then earliest projected
#      stockout date), then the fastest, then the cheapest route.
#   T6 every suggestion is shown, labelled by arrival timing.
#   T7 planned receipts are not counted (not guaranteed) but are mentioned.
#   T8 transfers are not sent to Gemini.
# Depot capacity is context only: it never blocks or ranks a transfer.
TRANSFER_DONOR_STATUSES = [STATUS_OVERSTOCK]
TRANSFER_RECEIVER_STATUSES = [STATUS_STOCKOUT, STATUS_RISK]

TIMING_IN_TIME = "arrives_in_time"
TIMING_AFTER_STOCKOUT = "arrives_after_projected_stockout"
TIMING_ALREADY_OUT = "receiver_already_in_stockout"

TRANSFER_ASSUMPTIONS_NOTE = (
    "Suggestions for planner review only, based on initial assumptions (not rules from "
    "the decision reference). They do not change any status or number in the analysis."
)
