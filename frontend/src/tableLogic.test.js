import { describe, expect, it } from "vitest";
import {
  DEFAULT_FILTERS,
  STATUS_ALL,
  STATUS_FLAGGED,
  filterRows,
  sortRows,
} from "./tableLogic.js";

// Same order the backend uses for status_counts.
const STATUS_ORDER = ["Stockout", "Stockout Risk", "Overstock", "Healthy / Normal", "Not Assessable"];

function row(depot, sku, status, severity, extra = {}) {
  return {
    depot_id: depot,
    sku_id: sku,
    category: "Staples",
    main_status: status,
    severity,
    unmet_demand: 0,
    days_of_cover: 10,
    potential_shelf_life_exposure: false,
    overdue_orders: [],
    data_quality_warnings: [],
    ...extra,
  };
}

const ids = (rows) => rows.map((r) => `${r.depot_id}/${r.sku_id}`);

describe("filterRows", () => {
  const rows = [
    row("D01", "S001", "Stockout", "Critical", { category: "Dairy" }),
    row("D01", "S002", "Healthy / Normal", null),
    row("D02", "S001", "Overstock", "Low", { potential_shelf_life_exposure: true }),
    row("D02", "S002", "Not Assessable", null, {
      data_quality_warnings: ["missing_inventory_record"],
    }),
    row("D03", "S001", "Stockout Risk", null, { overdue_orders: [{ po_id: "PO1" }] }),
  ];
  const run = (changes) => ids(filterRows(rows, { ...DEFAULT_FILTERS, ...changes }));

  it("hides only Healthy / Normal by default", () => {
    expect(run({})).toEqual(["D01/S001", "D02/S001", "D02/S002", "D03/S001"]);
  });

  it("shows every row with 'All statuses'", () => {
    expect(run({ status: STATUS_ALL })).toHaveLength(5);
  });

  it("filters by one main status", () => {
    expect(run({ status: "Healthy / Normal" })).toEqual(["D01/S002"]);
    expect(run({ status: "Not Assessable" })).toEqual(["D02/S002"]);
  });

  it("filters by depot", () => {
    expect(run({ status: STATUS_ALL, depot: "D02" })).toEqual(["D02/S001", "D02/S002"]);
  });

  it("filters by category", () => {
    expect(run({ category: "Dairy" })).toEqual(["D01/S001"]);
  });

  it("filters by severity", () => {
    expect(run({ severity: "Low" })).toEqual(["D02/S001"]);
  });

  it("filters by potential shelf-life exposure", () => {
    expect(run({ exposure: true })).toEqual(["D02/S001"]);
  });

  it("filters by overdue order", () => {
    expect(run({ overdue: true })).toEqual(["D03/S001"]);
  });

  it("filters by data-quality warning", () => {
    expect(run({ warning: true })).toEqual(["D02/S002"]);
  });

  it("combines filters", () => {
    expect(run({ status: STATUS_ALL, depot: "D01", severity: "Critical" })).toEqual(["D01/S001"]);
    expect(run({ depot: "D01", status: STATUS_FLAGGED, severity: "Low" })).toEqual([]);
  });
});

describe("sortRows", () => {
  const rows = [
    row("D06", "S016", "Overstock", "Low", { days_of_cover: 30.13 }),
    row("D05", "S013", "Overstock", "High", { days_of_cover: 70.37 }),
    row("D02", "S017", "Overstock", "Low", { days_of_cover: 40.94 }),
    row("D07", "S014", "Not Assessable", null, { unmet_demand: null, days_of_cover: null }),
    row("D01", "S012", "Stockout Risk", null, { days_of_cover: 2.24 }),
    row("D02", "S020", "Stockout", "Critical", { unmet_demand: 33, days_of_cover: 0 }),
    row("D01", "S001", "Healthy / Normal", null, { days_of_cover: 14.5 }),
    row("D01", "S009", "Stockout", "High", { unmet_demand: 0, days_of_cover: 0 }),
  ];
  const sorted = (key, reversed = false) => ids(sortRows(rows, STATUS_ORDER, key, reversed));

  it("default: status priority, then severity, then depot, then SKU", () => {
    expect(sorted("status")).toEqual([
      "D02/S020", // Stockout Critical
      "D01/S009", // Stockout High
      "D01/S012", // Stockout Risk
      "D05/S013", // Overstock High before the Low ones
      "D02/S017", // Overstock Low, D02 before D06
      "D06/S016",
      "D01/S001", // Healthy / Normal
      "D07/S014", // Not Assessable
    ]);
  });

  it("reverse flips status priority and severity", () => {
    expect(sorted("status", true)).toEqual([
      "D07/S014",
      "D01/S001",
      "D02/S017", // Overstock Low (depot order kept ascending)
      "D06/S016",
      "D05/S013",
      "D01/S012",
      "D01/S009",
      "D02/S020",
    ]);
  });

  it("severity: Critical, High, Medium, Low, then rows without severity", () => {
    expect(sorted("severity")).toEqual([
      "D02/S020", // Critical
      "D01/S009", // High (Stockout before Overstock)
      "D05/S013", // High
      "D02/S017", // Low
      "D06/S016",
      "D01/S012", // no severity: by status priority
      "D01/S001",
      "D07/S014",
    ]);
  });

  it("unmet demand: largest first, missing last in both directions", () => {
    expect(sorted("unmet")[0]).toBe("D02/S020");
    expect(sorted("unmet").at(-1)).toBe("D07/S014");
    expect(sorted("unmet", true).at(-1)).toBe("D07/S014");
  });

  it("days of cover: smallest first, missing last in both directions", () => {
    expect(sorted("cover").slice(0, 2)).toEqual(["D01/S009", "D02/S020"]); // both 0: by depot
    expect(sorted("cover").at(-1)).toBe("D07/S014");
    expect(sorted("cover", true)[0]).toBe("D05/S013");
    expect(sorted("cover", true).at(-1)).toBe("D07/S014");
  });

  it("does not change the input array", () => {
    const before = ids(rows);
    sortRows(rows, STATUS_ORDER, "cover", true);
    expect(ids(rows)).toEqual(before);
  });
});
