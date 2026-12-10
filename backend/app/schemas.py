"""Response shapes for the API (blueprint section G).

These models only describe and check the JSON; they calculate nothing.
`X | None` means the field is always present and is null when unknown.
"""

from __future__ import annotations

import datetime as dt

from pydantic import BaseModel


class ProjectionDay(BaseModel):
    date: dt.date
    forecast_demand: float
    planned_receipts: int
    stock_before_receipt: float
    projected_eod_stock: float


class PlannedReceipt(BaseModel):
    po_id: str
    expected_arrival_date: dt.date
    quantity: int


class OverdueOrder(BaseModel):
    po_id: str
    order_date: dt.date
    expected_arrival_date: dt.date
    quantity: int
    days_overdue: int
    overdue_label: str


class Row(BaseModel):
    depot_id: str
    city: str
    region: str
    sku_id: str
    sku_name: str
    category: str
    shelf_life_days: int
    main_status: str
    severity: str | None
    closing_stock: int | None
    closing_source: str | None
    units_demanded: int | None
    units_sold: int | None
    unmet_demand: int | None
    unmet_demand_rate_pct: float | None
    average_daily_demand: float | None
    demand_window_days: int | None
    demand_observation_count: int
    days_of_cover: float | None
    target_stock: float | None
    excess_stock: float | None
    cover_to_shelf_life_pct: float | None
    potential_shelf_life_exposure: bool
    consecutive_days_out: int | None
    risk_horizon_days: int
    projected_stockout_date: dt.date | None
    projection: list[ProjectionDay]
    planned_receipts: list[PlannedReceipt]
    overdue_orders: list[OverdueOrder]
    reason: str
    data_quality_warnings: list[str]


class DepotCapacity(BaseModel):
    depot_id: str
    city: str
    region: str
    storage_capacity_units: int
    known_closing_stock: int | None
    reconstructed_sku_count: int
    missing_sku_count: int
    capacity_status: str
    capacity_utilisation_pct: float | None


class DataQuality(BaseModel):
    exact_duplicate_rows_removed_total: int
    exact_duplicate_rows_on_date: int
    conflicting_keys: int
    reconstructed_closing_rows_on_date: int


class AnalysisResponse(BaseModel):
    date: dt.date
    status_counts: dict[str, int]
    data_quality: DataQuality
    depots: list[DepotCapacity]
    rows: list[Row]


class HealthResponse(BaseModel):
    status: str
    datasets_loaded: int
    exact_duplicate_rows_removed_total: int
    conflicting_keys: int
    reconstructed_closing_rows: int


class DepotInfo(BaseModel):
    depot_id: str
    city: str
    region: str
    storage_capacity_units: int
    replenishment_lead_time_days: int


class SkuInfo(BaseModel):
    sku_id: str
    sku_name: str
    category: str
    shelf_life_days: int


class MetadataResponse(BaseModel):
    analysis_start: dt.date
    analysis_end: dt.date
    depots: list[DepotInfo]
    skus: list[SkuInfo]
    thresholds: dict[str, int]


class SummaryResponse(BaseModel):
    date: dt.date
    ai_summary: str | None
    ai_status: str
    fallback_summary: str
    model: str | None


class TransferSuggestion(BaseModel):
    """Phase 7: one suggested transfer (initial assumptions, planner review only)."""

    rank: int
    sku_id: str
    sku_name: str
    case_size: int
    cases: int
    quantity_units: int
    from_depot_id: str
    from_city: str
    to_depot_id: str
    to_city: str
    receiver_status: str
    receiver_severity: str | None
    receiver_closing_stock: float
    receiver_target_stock: float
    receiver_need_after: float
    donor_days_of_cover: float
    donor_excess_before: float
    donor_excess_after: float
    transfer_lead_time_days: int
    arrival_date: dt.date
    projected_stockout_date: dt.date | None
    timing: str
    distance_km: float
    cost_per_unit_inr: float
    total_cost_inr: float
    reason: str


class TransferResponse(BaseModel):
    date: dt.date
    note: str
    receivers_total: int
    receivers_with_same_sku_donor: int
    suggestions: list[TransferSuggestion]
