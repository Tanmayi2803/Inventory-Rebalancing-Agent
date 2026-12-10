import { describe, expect, it } from "vitest";
import {
  MISSING,
  closingStockDisplay,
  countOf,
  dataQualityText,
  formatDays,
  formatPercent,
  formatQuantity,
  statusClass,
  summaryErrorText,
  transferTimingLabel,
  formatInr,
  warningLabel,
} from "./format.js";

describe("number formatting", () => {
  it("shows missing values as a dash, never 0", () => {
    expect(formatQuantity(null)).toBe(MISSING);
    expect(formatDays(null)).toBe(MISSING);
    expect(formatPercent(null)).toBe(MISSING);
    expect(formatQuantity(undefined)).toBe(MISSING);
  });

  it("keeps a real 0 as 0", () => {
    expect(formatQuantity(0)).toBe("0");
    expect(formatDays(0)).toBe("0");
    expect(formatPercent(0)).toBe("0%");
  });

  it("rounds quantities to 2 decimals and drops trailing zeros", () => {
    expect(formatQuantity(88.92857142857143)).toBe("88.93");
    expect(formatQuantity(21)).toBe("21");
    expect(formatQuantity(4.5)).toBe("4.5");
    expect(formatQuantity(-28.714)).toBe("-28.71");
  });

  it("rounds days and percentages to 1 decimal", () => {
    expect(formatDays(70.37)).toBe("70.4");
    expect(formatDays(30.13)).toBe("30.1");
    expect(formatPercent(9.639)).toBe("9.6%");
    expect(formatPercent(100)).toBe("100%");
  });

  it("does not show negative zero", () => {
    expect(formatQuantity(-0.001)).toBe("0");
  });
});

describe("closing stock display", () => {
  const show = (source, stock) => closingStockDisplay({ closing_source: source, closing_stock: stock });

  it("observed stock: the number, no tag", () => {
    expect(show("observed", 263)).toEqual({ value: "263", tag: null });
  });

  it("reconstructed stock is tagged and never shown as observed", () => {
    expect(show("reconstructed", 295)).toEqual({ value: "295", tag: "Reconstructed" });
  });

  it("missing inventory row is marked, not 0", () => {
    expect(show("missing_record", null)).toEqual({ value: MISSING, tag: "Missing inventory row" });
  });

  it("unavailable closing stock is marked", () => {
    expect(show("unavailable", null)).toEqual({
      value: MISSING,
      tag: "Not available (blank, cannot be rebuilt)",
    });
  });

  it("conflicting rows (no source) are marked", () => {
    expect(show(null, null)).toEqual({ value: MISSING, tag: "Conflicting rows" });
  });
});

describe("data-quality line", () => {
  it("uses the singular for a count of 1", () => {
    expect(
      dataQualityText({
        exact_duplicate_rows_removed_total: 1,
        exact_duplicate_rows_on_date: 1,
        conflicting_keys: 1,
        reconstructed_closing_rows_on_date: 1,
      }),
    ).toBe(
      "Data quality: 1 exact duplicate row removed in total (1 on this date); " +
        "1 conflicting date-depot-SKU key; 1 closing stock reconstructed on this date.",
    );
  });

  it("uses the plural for a count of 2", () => {
    expect(
      dataQualityText({
        exact_duplicate_rows_removed_total: 2,
        exact_duplicate_rows_on_date: 2,
        conflicting_keys: 2,
        reconstructed_closing_rows_on_date: 2,
      }),
    ).toBe(
      "Data quality: 2 exact duplicate rows removed in total (2 on this date); " +
        "2 conflicting date-depot-SKU keys; 2 closing stocks reconstructed on this date.",
    );
  });

  it("21 September values read correctly", () => {
    expect(
      dataQualityText({
        exact_duplicate_rows_removed_total: 15,
        exact_duplicate_rows_on_date: 0,
        conflicting_keys: 0,
        reconstructed_closing_rows_on_date: 1,
      }),
    ).toBe(
      "Data quality: 15 exact duplicate rows removed in total (0 on this date); " +
        "0 conflicting date-depot-SKU keys; 1 closing stock reconstructed on this date.",
    );
  });

  it("countOf picks singular only for exactly 1", () => {
    expect(countOf(0, "row", "rows")).toBe("0 rows");
    expect(countOf(1, "row", "rows")).toBe("1 row");
    expect(countOf(2, "row", "rows")).toBe("2 rows");
  });
});

describe("summary panel error text", () => {
  it("a network failure reads 'network error.'", () => {
    const error = new Error("Backend not reachable at http://127.0.0.1:8000.");
    error.isNetworkError = true;
    expect(summaryErrorText(error)).toBe("network error.");
  });

  it("an HTTP error keeps the backend's message", () => {
    expect(summaryErrorText(new Error("date must be between 2026-06-01 and 2026-11-30"))).toBe(
      "date must be between 2026-06-01 and 2026-11-30",
    );
  });
});

describe("labels", () => {
  it("gives readable warning text and keeps unknown codes", () => {
    expect(warningLabel("missing_inventory_record")).toBe("Missing inventory record on this date");
    expect(warningLabel("something_new")).toBe("something_new");
  });

  it("builds status class names", () => {
    expect(statusClass("Stockout Risk")).toBe("status-stockout-risk");
    expect(statusClass("Healthy / Normal")).toBe("status-healthy-normal");
  });
});

describe("transfer display (Phase 7)", () => {
  it("labels the three backend timing codes", () => {
    expect(transferTimingLabel("arrives_in_time")).toBe(
      "Arrives on or before the projected stockout date",
    );
    expect(transferTimingLabel("arrives_after_projected_stockout")).toBe(
      "Arrives after the projected stockout date",
    );
    expect(transferTimingLabel("receiver_already_in_stockout")).toBe("Receiver already in stockout");
    expect(transferTimingLabel("something_new")).toBe("something_new");
  });

  it("shows rupees with 2 decimals and never invents a value", () => {
    expect(formatInr(488.4)).toBe("₹488.40");
    expect(formatInr(3591.36)).toBe("₹3591.36");
    expect(formatInr(null)).toBe("—");
  });

  it("labels never say in transit or stuck", () => {
    const labels = ["arrives_in_time", "arrives_after_projected_stockout", "receiver_already_in_stockout"]
      .map(transferTimingLabel)
      .join(" ")
      .toLowerCase();
    expect(labels).not.toMatch(/in transit|stuck/);
  });
});
