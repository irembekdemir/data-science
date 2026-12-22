"""Shared constants for the data center x water stress analysis."""
from __future__ import annotations

# --- Aqueduct 4.0 baseline water stress (bws) categories -------------------
# Source: WRI Aqueduct 4.0 data dictionary & technical note.
# bws_raw = gross water demand / available renewable supply.
BWS_CATEGORIES: dict[int, str] = {
    -1: "Arid & low water use",
    0: "Low (<10%)",
    1: "Low-medium (10-20%)",
    2: "Medium-high (20-40%)",
    3: "High (40-80%)",
    4: "Extremely high (>80%)",
}

# Display order (least to most stressed; "arid" shown last as it is a special case).
BWS_ORDER: list[int] = [0, 1, 2, 3, 4, -1]

# Aqueduct-style sequential ramp (yellow -> dark red) + neutral gray for "arid".
BWS_COLORS: dict[int, str] = {
    0: "#FFFF99",
    1: "#FFE600",
    2: "#FF9900",
    3: "#FF1900",
    4: "#990000",
    -1: "#808080",
}
NO_DATA_COLOR = "#E0E0E0"

# WRI advises treating "Arid & low water use" as high priority alongside High and
# Extremely high, so the main definition includes it; the strict one is a sensitivity check.
STRESSED_MAIN: frozenset[int] = frozenset({3, 4, -1})
STRESSED_STRICT: frozenset[int] = frozenset({3, 4})

NO_DATA_VALUE = -9999  # Aqueduct no-data flag (9999 on raw values = extreme scarcity, not missing)

# --- Future projections (CMIP6) --------------------------------------------
SCENARIOS: dict[str, str] = {
    "opt": "Optimistic (SSP1 RCP2.6)",
    "bau": "Business as usual (SSP3 RCP7.0)",
    "pes": "Pessimistic (SSP5 RCP8.5)",
}
FUTURE_YEARS: dict[str, int] = {"30": 2030, "50": 2050, "80": 2080}
BASELINE_YEAR_LABEL = 2019  # Aqueduct 4.0 baseline period ends 2019

# Categorical slots 1-3 of the validated default palette, fixed order per scenario.
SCENARIO_COLORS: dict[str, str] = {"opt": "#257de0", "bau": "#f47230", "pes": "#00b894"}

# --- Data center operators --------------------------------------------------
# Regex patterns matched (case-insensitive) against the OSM "operator" / "name" fields.
HYPERSCALERS: dict[str, str] = {
    "Google": r"\bgoogle\b",
    "Microsoft": r"\bmicrosoft\b|\bazure\b",
    "Amazon (AWS)": r"\bamazon\b|\baws\b",
    "Meta": r"\bmeta\b|\bfacebook\b",
    "Apple": r"\bapple\b",
    "Oracle": r"\boracle\b",
}

# Contiguous US bounding box (lon_min, lat_min, lon_max, lat_max) for maps.
CONUS_BBOX: tuple[float, float, float, float] = (-125.0, 24.0, -66.5, 49.5)

# Equal-area CRS for distances/areas in the US (NAD83 / Conus Albers).
EQUAL_AREA_CRS = "EPSG:5070"
WGS84 = "EPSG:4326"

# Ink colors for text (never series colors).
INK_PRIMARY = "#191919"
INK_SECONDARY = "#666666"
GRID_COLOR = "#E6E6E6"
