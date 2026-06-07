"""
nov.py  (aqi_compute.py)
────────────────────────
Step 2: Read multi-band pollutant GeoTIFF, convert units,
apply EPA AQI breakpoints per-pixel, and save:
  • AQI_multi_pollutants.tif  — per-pollutant AQI (multi-band)
  • AQI_overall.tif           — final AQI (max across pollutants)

Pollutants handled: NO2, SO2, CO, O3, CH4, HCHO
Unit conversion: mol/m² → µg/m³ (standard atmosphere, 25 °C)

Usage:
  python nov.py
"""

import numpy as np
import rasterio

# ── CONFIGURATION ─────────────────────────────────────────────────────────────
INPUT_MULTI  = "multi_pollutants.tif"
OUTPUT_MULTI = "AQI_multi_pollutants.tif"
OUTPUT_FINAL = "AQI_overall.tif"

# Molecular weights (g/mol)
MOLECULAR_WEIGHTS = {
    "NO2":  46.01,
    "SO2":  64.07,
    "CO":   28.01,
    "O3":   48.00,
    "CH4":  16.04,
    "HCHO": 30.03,
}

# mol/m² → µg/m³: multiply by MW × (1e6 g→µg) / (24.45 L/mol × 1e-3 m³/L)
# Simplified: factor = MW × 40_900   (at 1 atm, 25 °C, 1 m path)
MOL_M2_TO_UG_M3 = 1e6 / 24.45   # ≈ 40_900

# EPA AQI Breakpoints: (C_low, C_high, I_low, I_high)
AQI_BREAKPOINTS = {
    "NO2":  [(0, 53, 0, 50), (54, 100, 51, 100), (101, 360, 101, 150),
             (361, 649, 151, 200), (650, 1249, 201, 300), (1250, 2049, 301, 500)],
    "SO2":  [(0, 35, 0, 50), (36, 75, 51, 100), (76, 185, 101, 150),
             (186, 304, 151, 200), (305, 604, 201, 300), (605, 1004, 301, 500)],
    "CO":   [(0.0, 4.4, 0, 50), (4.5, 9.4, 51, 100), (9.5, 12.4, 101, 150),
             (12.5, 15.4, 151, 200), (15.5, 30.4, 201, 300), (30.5, 50.4, 301, 500)],
    "O3":   [(0, 54, 0, 50), (55, 70, 51, 100), (71, 85, 101, 150),
             (86, 105, 151, 200), (106, 200, 201, 300)],
    "HCHO": [(0, 6, 0, 50), (7, 12, 51, 100), (13, 35, 101, 150),
             (36, 50, 151, 200), (51, 100, 201, 300)],
    # CH4 not in standard AQI; skip
}


def calculate_aqi_array(conc: np.ndarray, pollutant: str) -> np.ndarray:
    """Vectorised AQI calculation for a 2-D concentration array."""
    bp_list = AQI_BREAKPOINTS.get(pollutant)
    if bp_list is None:
        return np.full_like(conc, np.nan, dtype=np.float32)

    aqi = np.full_like(conc, np.nan, dtype=np.float32)
    for c_lo, c_hi, i_lo, i_hi in bp_list:
        mask = (conc >= c_lo) & (conc <= c_hi)
        if mask.any():
            aqi[mask] = (i_hi - i_lo) / (c_hi - c_lo) * (conc[mask] - c_lo) + i_lo

    # Cap concentrations above highest breakpoint at AQI 500
    above = conc > bp_list[-1][1]
    aqi[above & np.isfinite(conc)] = 500.0
    return aqi


# ── MAIN ──────────────────────────────────────────────────────────────────────
with rasterio.open(INPUT_MULTI) as src:
    band_names = list(src.descriptions)
    profile    = src.profile.copy()
    data       = src.read().astype(np.float32)
    data[data == src.nodata] = np.nan

print(f"Input: {INPUT_MULTI}  —  bands: {band_names}")

aqi_layers = []
for i, name in enumerate(band_names):
    conc = data[i].copy()
    name_upper = name.upper() if name else ""

    # ── Unit conversion ──────────────────────────────────────────
    if name_upper in MOLECULAR_WEIGHTS and name_upper != "CH4":
        conc = conc * MOLECULAR_WEIGHTS[name_upper] * MOL_M2_TO_UG_M3

    # Estimate ppb for CO (used in EPA table)
    if name_upper == "CO":
        conc = conc / 1000.0    # µg/m³ → ppm (rough) for CO breakpoints in ppm

    aqi_band = calculate_aqi_array(conc, name_upper)
    aqi_layers.append(aqi_band)

    valid = np.count_nonzero(np.isfinite(aqi_band))
    print(f"  {name_upper:5s}: {valid} valid pixels, "
          f"AQI range [{np.nanmin(aqi_band):.0f}, {np.nanmax(aqi_band):.0f}]")

# ── Per-pollutant AQI GeoTIFF ─────────────────────────────────────────────────
profile.update(count=len(aqi_layers), dtype="float32", compress="lzw", nodata=-9999)
with rasterio.open(OUTPUT_MULTI, "w", **profile) as dst:
    for i, (band, name) in enumerate(zip(aqi_layers, band_names), start=1):
        out = band.copy()
        out[np.isnan(out)] = -9999
        dst.write(out, i)
        dst.set_band_description(i, f"{name}_AQI")

print(f"\n✅  Saved per-pollutant AQI → {OUTPUT_MULTI}")

# ── Overall AQI (max across pollutants) ───────────────────────────────────────
aqi_stack   = np.stack(aqi_layers, axis=0)
overall_aqi = np.nanmax(aqi_stack, axis=0)

profile.update(count=1)
with rasterio.open(OUTPUT_FINAL, "w", **profile) as dst:
    out = overall_aqi.copy()
    out[np.isnan(out)] = -9999
    dst.write(out, 1)
    dst.set_band_description(1, "Overall_AQI")

print(f"✅  Saved overall AQI       → {OUTPUT_FINAL}")
print(f"\n   Overall AQI range: [{np.nanmin(overall_aqi):.0f}, {np.nanmax(overall_aqi):.0f}]")
