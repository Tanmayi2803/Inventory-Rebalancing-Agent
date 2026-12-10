"""Phase 6: Gemini payload, prompt, call handling and output check.

No test reaches Google: the autouse fixture in conftest.py blocks the real
HTTP call and clears GEMINI_API_KEY / GEMINI_MODEL. Tests that need a reply
install a fake post_json.
"""

from __future__ import annotations

import json

import httpx2
import pytest

from app import config, gemini_client
from app.analysis import analyze_date
from app.gemini_client import (
    GeminiUnavailable,
    build_payload,
    build_prompt,
    check_summary,
    explain,
    extract_text,
    read_settings,
)
from app.gemini_client import post_json as real_post_json  # saved before the safety fixture replaces it

FAKE_KEY = "fake-key-123-do-not-leak"
FAKE_MODEL = "fake-model-1"

PAYLOAD_ROW_FIELDS = [
    "depot_id", "city", "sku_id", "sku_name", "main_status", "severity",
    "closing_stock", "closing_source", "unmet_demand", "average_daily_demand",
    "days_of_cover", "projected_stockout_date", "excess_stock",
    "cover_to_shelf_life_pct", "potential_shelf_life_exposure", "overdue_orders",
    "reason", "data_quality_warnings",
]


def reply(text: str, finish: str = "STOP") -> dict:
    """A reply shaped like Gemini's generateContent answer."""
    return {"candidates": [{"content": {"parts": [{"text": text}]}, "finishReason": finish}]}


@pytest.fixture(scope="module")
def nov30(clean_data):
    return analyze_date(clean_data, "2026-11-30")


# ---------------------------------------------------------------------------
# Payload
# ---------------------------------------------------------------------------


def made_up_row(depot, sku, status, severity) -> dict:
    return {
        "depot_id": depot, "city": "Town", "sku_id": sku, "sku_name": "Item",
        "main_status": status, "severity": severity, "closing_stock": 10.0,
        "closing_source": "observed", "unmet_demand": 0.0,
        "average_daily_demand": 3.456, "days_of_cover": 2.8901,
        "projected_stockout_date": None, "excess_stock": None,
        "cover_to_shelf_life_pct": 1.55, "potential_shelf_life_exposure": False,
        "overdue_orders": [], "planned_receipts": [{"po_id": "PX", "quantity": 5}],
        "projection": [{"date": "2026-01-02"}], "reason": "r", "data_quality_warnings": [],
    }


def made_up_result(rows: list[dict]) -> dict:
    return {
        "date": "2026-01-01",
        "status_counts": {s: 0 for s in config.ALL_STATUSES},
        "data_quality": {},
        "depots": [],
        "rows": rows,
    }


def test_payload_order_follows_blueprint_i():
    rows = [
        made_up_row("D01", "S001", config.STATUS_NOT_ASSESSABLE, None),
        made_up_row("D01", "S002", config.STATUS_OVERSTOCK, "Low"),
        made_up_row("D01", "S003", config.STATUS_HEALTHY, None),
        made_up_row("D02", "S004", config.STATUS_STOCKOUT, "High"),
        made_up_row("D01", "S005", config.STATUS_OVERSTOCK, "High"),
        made_up_row("D01", "S006", config.STATUS_RISK, None),
        made_up_row("D01", "S007", config.STATUS_OVERSTOCK, "Medium"),
        made_up_row("D03", "S008", config.STATUS_STOCKOUT, "Critical"),
        made_up_row("D01", "S009", config.STATUS_STOCKOUT, "Critical"),
    ]
    payload = build_payload(made_up_result(rows))
    assert [r["sku_id"] for r in payload["rows"]] == [
        "S009",  # Stockout Critical, D01
        "S008",  # Stockout Critical, D03
        "S004",  # Stockout High
        "S006",  # Stockout Risk
        "S005",  # Overstock High
        "S007",  # Overstock Medium
        "S002",  # Overstock Low
        "S001",  # Not Assessable
    ]  # S003 (Healthy / Normal) is not sent
    assert payload["rows_supplied"] == 8
    assert payload["rows_omitted"] == 0


def test_payload_cap_counts_omitted_rows():
    rows = [made_up_row("D01", f"S{i:03d}", config.STATUS_NOT_ASSESSABLE, None) for i in range(5)]
    payload = build_payload(made_up_result(rows), max_rows=3)
    assert payload["rows_supplied"] == 3
    assert payload["rows_omitted"] == 2
    assert [r["sku_id"] for r in payload["rows"]] == ["S000", "S001", "S002"]


def test_payload_rounds_like_the_reason_text_and_drops_unagreed_fields():
    payload = build_payload(made_up_result([made_up_row("D01", "S001", config.STATUS_RISK, None)]))
    row = payload["rows"][0]
    assert list(row) == PAYLOAD_ROW_FIELDS
    assert row["closing_stock"] == 10 and isinstance(row["closing_stock"], int)
    assert row["unmet_demand"] == 0
    assert row["average_daily_demand"] == 3.46
    assert row["days_of_cover"] == 2.9
    assert row["cover_to_shelf_life_pct"] == 1.6
    assert row["excess_stock"] is None
    assert "projection" not in row and "planned_receipts" not in row


def test_30_november_payload(nov30):
    payload = build_payload(nov30)
    assert config.GEMINI_MAX_ROWS == 30
    assert payload["date"] == "2026-11-30"
    assert payload["status_counts"] == nov30["status_counts"]
    assert payload["data_quality"] == nov30["data_quality"]
    assert len(payload["depot_capacity"]) == 8
    assert payload["rows_supplied"] == 15
    assert payload["rows_omitted"] == 0
    assert [(r["main_status"], r["severity"]) for r in payload["rows"]] == (
        [("Stockout", "Critical")] * 4
        + [("Stockout Risk", None)] * 7
        + [("Overstock", "High")]
        + [("Overstock", "Low")] * 3
    )
    assert all(r["main_status"] != config.STATUS_HEALTHY for r in payload["rows"])
    assert all(list(r) == PAYLOAD_ROW_FIELDS for r in payload["rows"])
    d01_s004 = payload["rows"][0]
    assert (d01_s004["depot_id"], d01_s004["sku_id"]) == ("D01", "S004")
    assert d01_s004["average_daily_demand"] == 88.93
    assert d01_s004["overdue_orders"] == [
        {"po_id": "PO000059", "days_overdue": 22, "overdue_label": "Late more than 2 days"}
    ]
    # No raw CSV columns are sent.
    text = json.dumps(payload)
    for raw_column in ["opening_stock", "units_received", "unit_cost_inr", "case_size",
                       "transfer_cost_per_unit_inr", "actual_arrival_date"]:
        assert raw_column not in text


def test_1_june_payload_is_capped_at_30_of_160(clean_data):
    payload = build_payload(analyze_date(clean_data, "2026-06-01"))
    assert payload["rows_supplied"] == 30
    assert payload["rows_omitted"] == 130
    assert all(r["main_status"] == config.STATUS_NOT_ASSESSABLE for r in payload["rows"])


# ---------------------------------------------------------------------------
# Prompt
# ---------------------------------------------------------------------------


def test_prompt_contains_every_rule_and_the_payload(nov30):
    payload = build_payload(nov30)
    prompt = build_prompt(payload)
    instructions = prompt[: -len(json.dumps(payload, ensure_ascii=False, indent=1))]
    for rule in [
        # Content and order
        "One sentence with the status counts",
        'name each row by depot ID, city and product name, for example "D01 Mumbai, Sunflower Oil 1L", with its unmet demand and its overdue order, if any',
        "Stockout Risk: all rows in one sentence, with each row's projected stockout date and its overdue order, if any",
        '"Watch list (projected to run out, not confirmed): D01 Mumbai Sugar 1kg 2026-12-04 (PO000074, due today, not yet received);',
        "Stockout Risk is a watch list based on a projection, not a confirmed stockout",
        'Then write exactly: "Planned receipts are not guaranteed."',
        "Overstock: each row with its days of cover",
        "one sentence naming only the depot with the highest and the depot with the lowest capacity_utilisation_pct, copied from the JSON with a % sign",
        '"All 8 depots have complete data; utilisation is highest at D02 Pune 59.7% and lowest at D04 Nagpur 32.9%."',
        "Do not list the other depots and do not calculate anything",
        'Call these percentages "utilisation", never "capacity"',
        "If any depot's capacity_status is incomplete, say which depot has incomplete data",
        "If nothing is, write nothing about data quality, not even exact duplicates",
        "If rows_omitted is more than 0",
        # Orders
        "Put each overdue order in brackets straight after its row",
        '"due today, not yet received" when its overdue_label is "Due today", otherwise "N days late" using days_overdue ("1 day late" when it is 1)',
        'Examples: "(PO000059, 22 days late)", "(PO000181, due today, not yet received)"',
        "Never write the label and the day count together",
        "Say once that overdue or unconfirmed orders are not counted as stock",
        'Never describe an order as "in transit" or "stuck"',
        # Rules
        "Use only facts and numbers that appear in the JSON",
        "Copy every number exactly as it is written in the JSON",
        "no thousands separators",
        "Do not calculate new numbers",
        "Write every date exactly as YYYY-MM-DD",
        "Do not change, upgrade or downgrade any status or severity",
        "Do not suggest transfers, order quantities or any action the data does not contain",
        "You may point out facts in the data, such as an overdue purchase order",
        "Never write a word containing an underscore, and never write JSON field names",
        "About 220 words, never more than 250",
    ]:
        assert instructions.count(rule) == 1, rule
    # Each rule appears once, and the old "incomplete depot capacity" wording is gone.
    for phrase in ["in transit", "not guaranteed", "watch list", "not counted as stock", "underscore"]:
        assert instructions.count(phrase) == 1, phrase
    assert "depot capacity" not in instructions
    assert prompt.endswith(json.dumps(payload, ensure_ascii=False, indent=1))


# ---------------------------------------------------------------------------
# Settings and the HTTP call (fake)
# ---------------------------------------------------------------------------


def test_missing_key_or_model_is_unavailable_without_a_call(monkeypatch):
    with pytest.raises(GeminiUnavailable):
        read_settings()
    monkeypatch.setenv("GEMINI_API_KEY", FAKE_KEY)
    with pytest.raises(GeminiUnavailable):
        read_settings()
    monkeypatch.setenv("GEMINI_MODEL", "models/" + FAKE_MODEL)
    assert read_settings() == (FAKE_KEY, FAKE_MODEL)


def test_explain_success_sends_key_in_header_only(monkeypatch, nov30):
    seen = {}

    def fake_post(url, body, api_key, timeout):
        seen.update(url=url, body=body, api_key=api_key, timeout=timeout)
        return reply("On 2026-11-30 there are 4 Stockout rows. D01 S004 has PO000059 22 days overdue.")

    monkeypatch.setattr(gemini_client, "post_json", fake_post)
    text = explain(nov30, FAKE_KEY, FAKE_MODEL)
    assert text.startswith("On 2026-11-30 there are 4 Stockout rows.")
    assert seen["url"] == (
        "https://generativelanguage.googleapis.com/v1beta/models/fake-model-1:generateContent"
    )
    assert FAKE_KEY not in seen["url"]
    assert seen["api_key"] == FAKE_KEY
    assert seen["timeout"] == 30
    assert seen["body"]["generationConfig"] == {"temperature": 0.2, "maxOutputTokens": 2048}
    assert seen["body"]["contents"][0]["parts"][0]["text"] == build_prompt(build_payload(nov30))


REQUEST = httpx2.Request("POST", "https://example.invalid/models/x:generateContent")


def http_error(code: int) -> httpx2.HTTPStatusError:
    response = httpx2.Response(code, json={"error": {"message": "Quota exceeded"}}, request=REQUEST)
    return httpx2.HTTPStatusError("error", request=REQUEST, response=response)


@pytest.mark.parametrize(
    "error, expected",
    [
        (http_error(429), "HTTP 429 Quota exceeded"),
        (http_error(500), "HTTP 500"),
        (httpx2.ConnectError("CERTIFICATE_VERIFY_FAILED", request=REQUEST), "network error"),
        (httpx2.ReadTimeout("timed out", request=REQUEST), "timeout"),
        (json.JSONDecodeError("bad", "x", 0), "bad reply"),
    ],
)
def test_call_failures_become_unavailable(monkeypatch, nov30, error, expected):
    def failing_post(*args, **kwargs):
        raise error

    monkeypatch.setattr(gemini_client, "post_json", failing_post)
    with pytest.raises(GeminiUnavailable, match=expected) as info:
        explain(nov30, FAKE_KEY, FAKE_MODEL)
    assert FAKE_KEY not in str(info.value)


@pytest.mark.parametrize(
    "bad_reply",
    [
        {},
        {"candidates": []},
        reply("Cut off mid-sente", finish="MAX_TOKENS"),
        reply("x", finish="SAFETY"),
        reply("   "),
    ],
)
def test_unusable_replies_are_rejected(bad_reply):
    with pytest.raises(GeminiUnavailable):
        extract_text(bad_reply)


def test_thought_parts_are_ignored():
    answer = {
        "candidates": [{
            "content": {"parts": [{"text": "thinking 999", "thought": True}, {"text": "Answer."}]},
            "finishReason": "STOP",
        }]
    }
    assert extract_text(answer) == "Answer."


# ---------------------------------------------------------------------------
# Output check (P6-5 A)
# ---------------------------------------------------------------------------


def test_check_accepts_supplied_numbers_dates_and_ids(nov30):
    payload = build_payload(nov30)
    check_summary(
        "On 2026-11-30, 4 depot-SKU pairs are in Stockout and 7 are on the Stockout Risk watch "
        "list. D01 Mumbai / S004 Sunflower Oil 1L: 50 units of demand were not met; average "
        "daily demand is 88.93. Purchase order PO000059 is 22 days overdue. D05 S013 is "
        "Overstock (High) at 70.4 days of cover. 15 exact duplicate rows were removed.",
        payload,
    )


def test_check_treats_equal_values_as_equal(nov30):
    payload = build_payload(nov30)
    check_summary("Average daily demand 88.930; 4.0 stockouts; PO 059.", payload)


@pytest.mark.parametrize(
    "text, culprit",
    [
        ("D01 S004 average daily demand is about 89.", "89"),
        ("There are 9999 units overdue.", "9999"),
        ("Stock may run out on 2026-12-25.", "2026-12-25"),
        ("PO000059 is in transit.", "in transit"),
        ("PO000059 is IN-TRANSIT.", "IN-TRANSIT"),
        ("The order seems stuck.", "stuck"),
    ],
)
def test_check_rejects_and_names_the_culprit(nov30, text, culprit):
    with pytest.raises(GeminiUnavailable, match="rejected") as info:
        check_summary(text, build_payload(nov30))
    assert culprit in str(info.value)


def test_check_accepts_supplied_percentages_with_a_percent_sign(nov30):
    check_summary(
        "All 8 depots have complete data; utilisation is highest at D02 Pune 59.7% "
        "and lowest at D04 Nagpur 32.9%. D01 Mumbai, Sunflower Oil 1L (PO000059, 22 days late); "
        "D01 Mumbai Sugar 1kg 2026-12-04 (PO000074, due today, not yet received).",
        build_payload(nov30),
    )


def test_check_rejects_an_unsupplied_percentage(nov30):
    with pytest.raises(GeminiUnavailable, match=r"\['61.2'\]"):
        check_summary("Utilisation is highest at 61.2%.", build_payload(nov30))


def test_check_accepts_exactly_250_words(nov30):
    text = " ".join(["stock"] * 250)
    assert len(text.split()) == 250
    check_summary(text, build_payload(nov30))


def test_check_rejects_251_words(nov30):
    text = " ".join(["stock"] * 251)
    with pytest.raises(GeminiUnavailable, match="rejected: 251 words, more than the limit of 250"):
        check_summary(text, build_payload(nov30))


@pytest.mark.parametrize(
    "text, culprit",
    [
        ("D01 Mumbai has a projected_stockout_date of 2026-12-04.", "projected_stockout_date"),
        ("There are 0 rows_omitted.", "rows_omitted"),
        ("Note: _hidden word.", "_hidden"),
    ],
)
def test_check_rejects_a_word_with_an_underscore(nov30, text, culprit):
    with pytest.raises(GeminiUnavailable, match="rejected: word with an underscore") as info:
        check_summary(text, build_payload(nov30))
    assert culprit in str(info.value)


def test_check_does_not_let_date_parts_count_as_numbers(nov30):
    # "2026" only appears inside dates in the payload, so on its own it is unsupported.
    with pytest.raises(GeminiUnavailable, match=r"\['2026'\]"):
        check_summary("Data for 2026.", build_payload(nov30))


def test_explain_rejects_an_unsupported_number(monkeypatch, nov30):
    monkeypatch.setattr(
        gemini_client, "post_json", lambda *a, **k: reply("Transfer 120 units from D02 to D01.")
    )
    with pytest.raises(GeminiUnavailable, match="120"):
        explain(nov30, FAKE_KEY, FAKE_MODEL)


def test_post_json_uses_httpx2_with_key_in_header(monkeypatch):
    """The real post_json, with httpx2.post replaced by a recorder (no network)."""
    seen = {}

    def fake_httpx2_post(url, json, headers, timeout):
        seen.update(url=url, json=json, headers=headers, timeout=timeout)
        return httpx2.Response(200, json=reply("ok"), request=httpx2.Request("POST", url))

    monkeypatch.setattr(gemini_client.httpx2, "post", fake_httpx2_post)
    out = real_post_json("https://example.invalid/x", {"a": 1}, FAKE_KEY, 30)
    assert out == reply("ok")
    assert seen["headers"] == {"Content-Type": "application/json", "x-goog-api-key": FAKE_KEY}
    assert FAKE_KEY not in seen["url"]
    assert seen["timeout"] == 30


def test_post_json_raises_on_http_error(monkeypatch):
    monkeypatch.setattr(
        gemini_client.httpx2, "post",
        lambda url, **k: httpx2.Response(429, json={}, request=httpx2.Request("POST", url)),
    )
    with pytest.raises(httpx2.HTTPStatusError):
        real_post_json("https://example.invalid/x", {}, FAKE_KEY, 30)
