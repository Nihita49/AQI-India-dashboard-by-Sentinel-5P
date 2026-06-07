"""
aqivisual.py
────────────
Step 3: Visualise AQI_overall.tif as an interactive Folium map clipped to India.

Outputs:
  AQI_map_India.html  — interactive Leaflet/Folium map

Requirements:
  pip install rasterio folium geopandas shapely pillow

Usage:
  python aqivisual.py
"""

import numpy as np
import folium
import rasterio
from rasterio.mask import mask as rio_mask
from rasterio.warp import calculate_default_transform, reproject, Resampling
from rasterio.enums import Resampling as RsEnum
from matplotlib import colormaps
from PIL import Image
import geopandas as gpd
from shapely.geometry import mapping

# ── CONFIGURATION ─────────────────────────────────────────────────────────────
AQI_FILE    = "AQI_overall.tif"
STATES_FILE = "India_States.geojson"
OUTPUT_MAP  = "AQI_map_India.html"
OPACITY     = 0.82
ZOOM_START  = 5

# AQI legend tiers
LEGEND = [
    ("#00e400", "Good (0 – 50)"),
    ("#ffff00", "Moderate (51 – 100)"),
    ("#ff7e00", "Unhealthy for Sensitive (101 – 150)"),
    ("#ff0000", "Unhealthy (151 – 200)"),
    ("#8f3f97", "Very Unhealthy (201 – 300)"),
    ("#7e0023", "Hazardous (301 – 500)"),
]


# ── 1. LOAD INDIA BOUNDARY ────────────────────────────────────────────────────
states = gpd.read_file(STATES_FILE).to_crs(epsg=4326)
india_union = states.unary_union
india_geom  = [mapping(india_union)]
print(f"Loaded {len(states)} state features")

# ── 2. REPROJECT RASTER TO EPSG:4326 IF NEEDED ───────────────────────────────
with rasterio.open(AQI_FILE) as src:
    src_crs = src.crs
    if src_crs.to_epsg() != 4326:
        print("Reprojecting raster to EPSG:4326 ...")
        transform, w, h = calculate_default_transform(
            src_crs, "EPSG:4326", src.width, src.height, *src.bounds
        )
        profile = src.profile.copy()
        profile.update(crs="EPSG:4326", transform=transform, width=w, height=h)
        temp_path = "AQI_4326_tmp.tif"
        with rasterio.open(temp_path, "w", **profile) as dst:
            reproject(
                source=rasterio.band(src, 1),
                destination=rasterio.band(dst, 1),
                src_transform=src.transform,
                src_crs=src_crs,
                dst_transform=transform,
                dst_crs="EPSG:4326",
                resampling=RsEnum.bilinear,
            )
        raster_path = temp_path
    else:
        raster_path = AQI_FILE

# ── 3. CLIP TO INDIA BOUNDARY ─────────────────────────────────────────────────
with rasterio.open(raster_path) as src:
    clipped, clipped_transform = rio_mask(src, india_geom, crop=True)
    clipped_meta = src.meta.copy()

clipped_meta.update({
    "driver":    "GTiff",
    "height":    clipped.shape[1],
    "width":     clipped.shape[2],
    "transform": clipped_transform,
    "crs":       "EPSG:4326",
})
clipped_path = "AQI_India_clip.tif"
with rasterio.open(clipped_path, "w", **clipped_meta) as dst:
    dst.write(clipped)

# ── 4. RENDER COLOURED PNG OVERLAY ───────────────────────────────────────────
with rasterio.open(clipped_path) as src:
    aqi   = src.read(1).astype(float)
    nodata = src.nodata if src.nodata is not None else -9999
    bounds = src.bounds

# Mask no-data
valid_mask = aqi != nodata
aqi_masked = np.where(valid_mask, aqi, np.nan)

# Normalise 0-500 → 0-1 for colourmap
aqi_norm = np.clip(aqi_masked / 500.0, 0, 1)
aqi_norm  = np.nan_to_num(aqi_norm, nan=0)

cmap    = colormaps["RdYlGn_r"]
rgb     = (cmap(aqi_norm)[:, :, :3] * 255).astype(np.uint8)

# Preserve transparency for no-data areas
alpha          = (valid_mask * 220).astype(np.uint8)
rgba           = np.dstack([rgb, alpha])
overlay_path   = "AQI_overlay.png"
Image.fromarray(rgba, mode="RGBA").save(overlay_path)
print(f"Saved overlay image → {overlay_path}")

# ── 5. BUILD FOLIUM MAP ───────────────────────────────────────────────────────
centre_lat = (bounds.top  + bounds.bottom) / 2
centre_lon = (bounds.left + bounds.right)  / 2

m = folium.Map(
    location=[centre_lat, centre_lon],
    zoom_start=ZOOM_START,
    tiles=None,
)

# Base tile layer
folium.TileLayer(
    tiles="CartoDB dark_matter",
    name="Base (Dark)",
    control=True,
).add_to(m)

# AQI raster overlay
folium.raster_layers.ImageOverlay(
    name="AQI Heatmap",
    image=overlay_path,
    bounds=[[bounds.bottom, bounds.left], [bounds.top, bounds.right]],
    opacity=OPACITY,
    cross_origin=False,
).add_to(m)

# State borders
folium.GeoJson(
    states.__geo_interface__,
    name="State Borders",
    style_function=lambda _: {
        "fillOpacity": 0,
        "color":       "#ffffff",
        "weight":      0.6,
    },
    tooltip=folium.GeoJsonTooltip(fields=["ADM1_NAME"], aliases=["State:"]),
).add_to(m)

# Legend HTML
items_html = "\n".join(
    f'<div style="display:flex;align-items:center;gap:8px;margin:4px 0">'
    f'<span style="background:{c};width:14px;height:14px;display:inline-block;border-radius:3px"></span>'
    f'<span style="font-size:12px">{label}</span></div>'
    for c, label in LEGEND
)
legend_html = f"""
<div style="position:fixed;bottom:40px;left:40px;z-index:9999;
            background:rgba(10,14,20,0.9);color:#e8edf4;
            padding:14px 18px;border-radius:10px;
            border:1px solid #1e2d3d;font-family:monospace">
  <strong style="font-size:13px;letter-spacing:1px">AQI LEGEND</strong><br><br>
  {items_html}
</div>
"""
m.get_root().html.add_child(folium.Element(legend_html))
folium.LayerControl().add_to(m)

m.save(OUTPUT_MAP)
print(f"\n✅  Map saved → {OUTPUT_MAP}")
