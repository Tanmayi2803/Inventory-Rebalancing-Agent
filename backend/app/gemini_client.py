"""Gemini explains the Python results; it never calculates or classifies (blueprint I).

Flow for one date:
  1. build_payload(result): a compact copy of what Python already calculated:
     date, status counts, data quality, depot capacity notes and at most
     GEMINI_MAX_ROWS rows that are not Healthy / Normal, most serious first,
     plus how many rows were left out. No raw CSV data.
  2. build_prompt(payload): fixed instructions plus the payload as JSON.
  3. call_gemini(...): one POST to Gemini's generateContent endpoint with
     httpx2, no Gemini SDK. (P6-1 was A, urllib; switched to httpx2 as
     approved because this Python has no certificate store, while httpx2
     verifies certificates against the operating system's trust store.)
     The key goes in the x-goog-api-key header, never in the URL, a response
     or a log line.
  4. check_summary(text, payload): the reply must be at most GEMINI_MAX_WORDS
     words, contain no word with an underscore (a field name), not say
     "in transit" or "stuck", and every number and date in it must appear in
     the payload (P6-5 A). Otherwise the reply is rejected.

Any failure (no key or model, network error, HTTP error, quota limit, timeout,
unreadable or cut-off reply, failed check) raises GeminiUnavailable. The
caller then shows the Python fallback summary instead.
"""

from __future__ import annotations

import json
import logging
import os
import re
from decimal import Decimal, InvalidOperation
from urllib.parse import quote

import httpx2

from app import config

logger = logging.getLogger(__name__)


class GeminiUnavailable(Exception):
    """The AI summary cannot be used. The message is for the server log only."""


# ---------------------------------------------------------------------------
# 1. Payload
# ---------------------------------------------------------------------------

# Order of rows sent to Gemini (blueprint I, change log C11).
PAYLOAD_ORDER = [
    (config.STATUS_STOCKOUT, config.SEVERITY_CRITICAL),
    (config.STATUS_STOCKOUT, config.SEVERITY_HIGH),
    (config.STATUS_RISK, None),
    (config.STATUS_OVERSTOCK, config.SEVERITY_HIGH),
    (config.STATUS_OVERSTOCK, config.SEVERITY_MEDIUM),
    (config.STATUS_OVERSTOCK, config.SEVERITY_LOW),
    (config.STATUS_NOT_ASSESSABLE, None),
]

# Numbers are rounded the same way as the Python reason text (P4-3):
# 2 decimals for stock and demand, 1 for days and percentages.
TWO_DECIMALS = ["closing_stock", "unmet_demand", "average_daily_demand", "excess_stock"]
ONE_DECIMAL = ["days_of_cover", "cover_to_shelf_life_pct"]


def _num(value, decimals: int):
    """Round for reading; whole numbers become ints (21.0 -> 21). None stays None."""
    if value is None:
        return None
    rounded = round(float(value), decimals)
    if rounded == 0:
        return 0
    return int(rounded) if rounded.is_integer() else rounded


def _payload_row(row: dict) -> dict:
    """The fields agreed in P6-4, already calculated by Python."""
    out = {
        "depot_id": row["depot_id"],
        "city": row["city"],
        "sku_id": row["sku_id"],
        "sku_name": row["sku_name"],
        "main_status": row["main_status"],
        "severity": row["severity"],
        "closing_stock": _num(row["closing_stock"], 2),
        "closing_source": row["closing_source"],
        "unmet_demand": _num(row["unmet_demand"], 2),
        "average_daily_demand": _num(row["average_daily_demand"], 2),
        "days_of_cover": _num(row["days_of_cover"], 1),
        "projected_stockout_date": row["projected_stockout_date"],
        "excess_stock": _num(row["excess_stock"], 2),
        "cover_to_shelf_life_pct": _num(row["cover_to_shelf_life_pct"], 1),
        "potential_shelf_life_exposure": row["potential_shelf_life_exposure"],
        "overdue_orders": [
            {
                "po_id": po["po_id"],
                "days_overdue": po["days_overdue"],
                "overdue_label": po["overdue_label"],
            }
            for po in row["overdue_orders"]
        ],
        "reason": row["reason"],
        "data_quality_warnings": list(row["data_quality_warnings"]),
    }
    return out


def _rank(row: dict) -> int:
    key = (row["main_status"], row["severity"])
    if row["main_status"] in (config.STATUS_RISK, config.STATUS_NOT_ASSESSABLE):
        key = (row["main_status"], None)
    return PAYLOAD_ORDER.index(key)


def build_payload(result: dict, max_rows: int = config.GEMINI_MAX_ROWS) -> dict:
    """Compact, capped, ordered copy of one analysis result for the prompt."""
    flagged = [r for r in result["rows"] if r["main_status"] != config.STATUS_HEALTHY]
    flagged.sort(key=lambda r: (_rank(r), r["depot_id"], r["sku_id"]))
    sent = flagged[:max_rows]
    return {
        "date": result["date"],
        "status_counts": dict(result["status_counts"]),
        "data_quality": dict(result["data_quality"]),
        "depot_capacity": [
            {
                "depot_id": d["depot_id"],
                "city": d["city"],
                "capacity_status": d["capacity_status"],
                "capacity_utilisation_pct": _num(d["capacity_utilisation_pct"], 1),
                "reconstructed_sku_count": d["reconstructed_sku_count"],
                "missing_sku_count": d["missing_sku_count"],
            }
            for d in result["depots"]
        ],
        "rows_supplied": len(sent),
        "rows_omitted": len(flagged) - len(sent),
        "rows": [_payload_row(r) for r in sent],
    }


# ---------------------------------------------------------------------------
# 2. Prompt
# ---------------------------------------------------------------------------

INSTRUCTIONS = f"""You write a short end-of-day inventory briefing for a planner.
The JSON below was calculated by a Python rules engine. It is the only source you may use.

Content, in this order, in plain sentences:
1. One sentence with the status counts.
2. Stockouts: name each row by depot ID, city and product name, for example "D01 Mumbai, Sunflower Oil 1L", with its unmet demand and its overdue order, if any.
3. Stockout Risk: all rows in one sentence, with each row's projected stockout date and its overdue order, if any, for example "Watch list (projected to run out, not confirmed): D01 Mumbai Sugar 1kg 2026-12-04 (PO000074, due today, not yet received); D06 Surat Sugar 1kg 2026-12-03." Stockout Risk is a watch list based on a projection, not a confirmed stockout. Then write exactly: "Planned receipts are not guaranteed."
4. Overstock: each row with its days of cover.
5. Utilisation: one sentence naming only the depot with the highest and the depot with the lowest capacity_utilisation_pct, copied from the JSON with a % sign, for example "All 8 depots have complete data; utilisation is highest at D02 Pune 59.7% and lowest at D04 Nagpur 32.9%." Do not list the other depots and do not calculate anything. Call these percentages "utilisation", never "capacity". If any depot's capacity_status is incomplete, say which depot has incomplete data.
6. Data quality: only if a row on this date is missing, reconstructed or conflicting. If nothing is, write nothing about data quality, not even exact duplicates.
7. If rows_omitted is more than 0, say how many flagged rows are not covered.

Orders:
- Put each overdue order in brackets straight after its row: the order ID, then "due today, not yet received" when its overdue_label is "Due today", otherwise "N days late" using days_overdue ("1 day late" when it is 1). Examples: "(PO000059, 22 days late)", "(PO000181, due today, not yet received)". Never write the label and the day count together.
- Say once that overdue or unconfirmed orders are not counted as stock. Never describe an order as "in transit" or "stuck".

Rules:
- Use only facts and numbers that appear in the JSON. Do not use outside knowledge.
- Copy every number exactly as it is written in the JSON: same digits and decimals, no rounding, no thousands separators. Write numbers as digits.
- Do not calculate new numbers: no totals, differences, averages or percentages of your own.
- Write every date exactly as YYYY-MM-DD, as in the JSON.
- Do not change, upgrade or downgrade any status or severity.
- Do not suggest transfers, order quantities or any action the data does not contain. You may point out facts in the data, such as an overdue purchase order.
- Never write a word containing an underscore, and never write JSON field names; use ordinary words.
- No tables, headings or bullet lists. About {config.GEMINI_TARGET_WORDS} words, never more than {config.GEMINI_MAX_WORDS}.

Data:
"""


def build_prompt(payload: dict) -> str:
    return INSTRUCTIONS + json.dumps(payload, ensure_ascii=False, indent=1)


# ---------------------------------------------------------------------------
# 3. HTTP call (httpx2, certificates checked against the system trust store)
# ---------------------------------------------------------------------------


def read_settings() -> tuple[str, str]:
    """(api_key, model) from the environment, or GeminiUnavailable if either is missing."""
    api_key = os.environ.get(config.ENV_GEMINI_API_KEY, "").strip()
    model = os.environ.get(config.ENV_GEMINI_MODEL, "").strip()
    if not api_key or not model:
        raise GeminiUnavailable("GEMINI_API_KEY or GEMINI_MODEL is not set")
    return api_key, model.removeprefix("models/")


def _headers(api_key: str) -> dict:
    return {"Content-Type": "application/json", "x-goog-api-key": api_key}


def post_json(url: str, body: dict, api_key: str, timeout: float) -> dict:
    """POST JSON and return the decoded JSON reply. Tests replace this function.

    A non-2xx reply raises httpx2.HTTPStatusError.
    """
    response = httpx2.post(url, json=body, headers=_headers(api_key), timeout=timeout)
    response.raise_for_status()
    return response.json()


def list_models(api_key: str, timeout: float = config.GEMINI_TIMEOUT_SECONDS) -> list[dict]:
    """Models this key can use (GET /models). Generates no text."""
    models, page_token = [], None
    while True:
        params = {"pageSize": 1000, **({"pageToken": page_token} if page_token else {})}
        response = httpx2.get(
            f"{config.GEMINI_API_BASE}/models", params=params,
            headers=_headers(api_key), timeout=timeout,
        )
        response.raise_for_status()
        body = response.json()
        models += body.get("models", [])
        page_token = body.get("nextPageToken")
        if not page_token:
            return models


def _http_error_message(error: httpx2.HTTPStatusError) -> str:
    """Google's error message, if the body has one. Never contains the key."""
    try:
        return error.response.json()["error"]["message"][:300]
    except Exception:
        return ""


def call_gemini(prompt: str, api_key: str, model: str) -> dict:
    url = f"{config.GEMINI_API_BASE}/models/{quote(model, safe='-._')}:generateContent"
    body = {
        "contents": [{"role": "user", "parts": [{"text": prompt}]}],
        "generationConfig": {
            "temperature": config.GEMINI_TEMPERATURE,
            "maxOutputTokens": config.GEMINI_MAX_OUTPUT_TOKENS,
        },
    }
    try:
        return post_json(url, body, api_key, config.GEMINI_TIMEOUT_SECONDS)
    except httpx2.HTTPStatusError as error:   # includes 429 quota limits
        code = error.response.status_code
        raise GeminiUnavailable(f"HTTP {code} {_http_error_message(error)}".strip())
    except httpx2.TimeoutException:
        raise GeminiUnavailable(f"timeout after {config.GEMINI_TIMEOUT_SECONDS} s")
    except httpx2.TransportError as error:    # DNS, refused, SSL certificate, ...
        raise GeminiUnavailable(f"network error: {type(error).__name__}: {error}")
    except (ValueError, OSError) as error:    # bad JSON reply, connection reset
        raise GeminiUnavailable(f"bad reply: {type(error).__name__}")


def extract_text(reply: dict) -> str:
    """The reply text. A blocked, empty or cut-off reply is rejected."""
    try:
        candidate = reply["candidates"][0]
    except (KeyError, IndexError, TypeError):
        raise GeminiUnavailable("reply has no candidates")
    finish = candidate.get("finishReason")
    if finish != "STOP":
        raise GeminiUnavailable(f"reply not finished normally (finishReason {finish})")
    parts = candidate.get("content", {}).get("parts", [])
    text = "".join(p.get("text", "") for p in parts if not p.get("thought")).strip()
    if not text:
        raise GeminiUnavailable("reply text is empty")
    return text


# ---------------------------------------------------------------------------
# 4. Output check (P6-5 A)
# ---------------------------------------------------------------------------

DATE_RE = re.compile(r"\d{4}-\d{2}-\d{2}")
NUMBER_RE = re.compile(r"\d+(?:\.\d+)?")
FORBIDDEN_RE = re.compile(r"\bin[\s-]+transit\b|\bstuck\b", re.IGNORECASE)
UNDERSCORE_WORD_RE = re.compile(r"\S*_\S*")


def _canonical(number_text: str) -> str:
    """'000059' -> '59', '70.40' -> '70.4', '21.0' -> '21'."""
    try:
        value = Decimal(number_text)
    except InvalidOperation:
        return number_text
    text = format(value.normalize(), "f")
    return text


def _dates_and_numbers(text: str) -> tuple[set[str], set[str]]:
    """Whole dates, then every other number (digits inside IDs and names included).

    The sign is ignored, so -88.93 and 88.93 count as the same number.
    """
    dates = set(DATE_RE.findall(text))
    rest = DATE_RE.sub(" ", text)
    numbers = {_canonical(n) for n in NUMBER_RE.findall(rest)}
    return dates, numbers


def check_summary(text: str, payload: dict) -> None:
    """Reject a reply that is too long, uses forbidden wording or a field-name-like
    word, or uses a number or date the payload does not support."""
    words = len(text.split())
    if words > config.GEMINI_MAX_WORDS:
        raise GeminiUnavailable(
            f"rejected: {words} words, more than the limit of {config.GEMINI_MAX_WORDS}"
        )
    forbidden = FORBIDDEN_RE.search(text)
    if forbidden:
        raise GeminiUnavailable(f"rejected: forbidden wording {forbidden.group(0)!r}")
    underscore = UNDERSCORE_WORD_RE.search(text)
    if underscore:
        raise GeminiUnavailable(f"rejected: word with an underscore {underscore.group(0)!r}")
    supplied_dates, supplied_numbers = _dates_and_numbers(
        json.dumps(payload, ensure_ascii=False)
    )
    text_dates, text_numbers = _dates_and_numbers(text)
    bad_dates = sorted(text_dates - supplied_dates)
    if bad_dates:
        raise GeminiUnavailable(f"rejected: date not in the data {bad_dates}")
    bad_numbers = sorted(text_numbers - supplied_numbers, key=lambda n: (len(n), n))
    if bad_numbers:
        raise GeminiUnavailable(f"rejected: number not in the data {bad_numbers}")


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------


def explain(result: dict, api_key: str, model: str) -> str:
    """Gemini's checked explanation of one analysis result, or GeminiUnavailable."""
    payload = build_payload(result)
    text = extract_text(call_gemini(build_prompt(payload), api_key, model))
    check_summary(text, payload)
    return text
