"""
geo.py
──────
Step 1: Rasterize per-state pollutant CSVs (exported from Google Earth Engine)
into a single multi-band GeoTIFF (multi_pollutants.tif).

Each CSV contains columns:
  ADM1_NAME  — Indian state name
  mean       — Mean column density (mol/m² for trace gases, ppb for CH4)
  .geo       — GeoJSON polygon geometry (WKT-style JSON string)

Usage:
  python geo.py
"""

import pandas as pd
import geopandas as gpd
import json
from shapely.geometry import shape
import rasterio
from rasterio.features import rasterize
import numpy as np
import glob
import os

# ── CONFIGURATION ─────────────────────────────────────────────────────────────
CSV_FOLDER  = "."          # folder containing *_stats.csv files
OUTPUT_FILE = "multi_pollutants.tif"
PIXEL_SIZE  = 0.05         # ~5 km per pixel at equator

# ── 1. DISCOVER POLLUTANT FILES ───────────────────────────────────────────────
csv_files = glob.glob(os.path.join(CSV_FOLDER, "*_stats.csv"))
if not csv_files:
    raise FileNotFoundError(f"No *_stats.csv files found in {CSV_FOLDER!r}")

pollutant_names = [os.path.basename(f).split("_stats")[0].upper() for f in csv_files]
print(f"Found pollutants: {pollutant_names}")

# ── 2. LOAD CSVs → GeoDataFrames ──────────────────────────────────────────────
gdfs = []
for file, name in zip(csv_files, pollutant_names):
    df = pd.read_csv(file)
    if ".geo" not in df.columns:
        raise ValueError(f"Missing .geo column in {file}")
    df["geometry"] = df[".geo"].apply(lambda x: shape(json.loads(x)))
    gdf = gpd.GeoDataFrame(df, geometry="geometry").set_crs(epsg=4326)
    gdfs.append(gdf)
    print(f"  Loaded {name}: {len(gdf)} features")

# ── 3. DETERMINE RASTER EXTENT ────────────────────────────────────────────────
all_bounds = pd.concat(gdfs, ignore_index=True).total_bounds
minx, miny, maxx, maxy = all_bounds
width  = int((maxx - minx) / PIXEL_SIZE) + 1
height = int((maxy - miny) / PIXEL_SIZE) + 1
transform = rasterio.transform.from_origin(minx, maxy, PIXEL_SIZE, PIXEL_SIZE)
print(f"\nRaster grid: {width} × {height} pixels")

# ── 4. RASTERIZE EACH POLLUTANT ───────────────────────────────────────────────
raster_layers = []
for gdf, name in zip(gdfs, pollutant_names):
    # Use the first non-geometry, non-.geo column as value
    value_col = [c for c in gdf.columns if c not in [".geo", "geometry"]][0]
    shapes_iter = (
        (geom, float(val))
        for geom, val in zip(gdf.geometry, gdf[value_col])
        if not pd.isna(val)
    )
    band = rasterize(
        shapes_iter,
        out_shape=(height, width),
        transform=transform,
        fill=np.nan,
        dtype="float32",
    )
    raster_layers.append(band)
    valid_pct = np.count_nonzero(~np.isnan(band)) / band.size * 100
    print(f"  Rasterized {name}: {valid_pct:.1f}% valid pixels")

# ── 5. SAVE MULTI-BAND GEOTIFF ────────────────────────────────────────────────
profile = dict(
    driver="GTiff",
    height=height,
    width=width,
    count=len(raster_layers),
    dtype="float32",
    crs="EPSG:4326",
    transform=transform,
    compress="lzw",
)
with rasterio.open(OUTPUT_FILE, "w", **profile) as dst:
    for i, (band, name) in enumerate(zip(raster_layers, pollutant_names), start=1):
        dst.write(band, i)
        dst.set_band_description(i, name)

print(f"\n✅  Saved multi-band GeoTIFF → {OUTPUT_FILE}")
print(f"   Bands: {pollutant_names}")
