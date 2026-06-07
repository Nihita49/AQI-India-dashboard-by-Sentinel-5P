# 🌫️ AQI India — Air Quality Intelligence Dashboard

An end-to-end satellite data analysis project visualising **Air Quality Index (AQI)** across Indian states using **Google Earth Engine** and **Sentinel-5P TROPOMI** data.

![AQI Map Preview](assets/AQI_overlay.png)

---

## 📋 Project Overview

This project fetches multi-pollutant column-density data from GEE, processes it with Python geo-spatial tools, computes AQI values, and presents a polished interactive dashboard with state-level drill-down.

### Pollutants Analysed
| Gas | Sensor | Unit |
|-----|--------|------|
| NO₂ (Nitrogen Dioxide) | Sentinel-5P TROPOMI | mol/m² |
| SO₂ (Sulfur Dioxide)   | Sentinel-5P TROPOMI | mol/m² |
| CO (Carbon Monoxide)   | Sentinel-5P TROPOMI | mol/m² |
| O₃ (Ozone)             | Sentinel-5P TROPOMI | mol/m² |
| CH₄ (Methane)          | Sentinel-5P TROPOMI | ppb    |
| HCHO (Formaldehyde)    | Sentinel-5P TROPOMI | mol/m² |

---

## 📁 Repository Structure

```
aqi-india-project/
│
├── index.html                    # 🌐 Interactive AQI Dashboard (open in browser)
│
├── data/
│   └── aqi_data.json             # Processed state-level AQI values
│
├── assets/
│   └── AQI_overlay.png           # Raster overlay image for map
│
├── scripts/
│   ├── geo.py                    # Step 1: CSV → multi-band GeoTIFF
│   ├── nov.py                    # Step 2: GeoTIFF → per-pixel AQI GeoTIFF
│   ├── aqivisual.py              # Step 3: AQI GeoTIFF → Folium HTML map
│   └── state_aqi_summary.py      # Step 4: State-level AQI JSON/CSV export
│
├── AQI_map_clean.html            # Pre-generated Folium map (embed in dashboard)
├── requirements.txt
└── README.md
```

---

## 🚀 Quick Start

### 1. Install dependencies
```bash
pip install -r requirements.txt
```

### 2. Run the pipeline (if you have the raw CSV files)
```bash
# Step 1: Rasterize pollutant CSVs
python scripts/geo.py

# Step 2: Compute AQI GeoTIFFs
python scripts/nov.py

# Step 3: Generate Folium map
python scripts/aqivisual.py

# Step 4: Export state-level summary
python scripts/state_aqi_summary.py
```

### 3. View the dashboard
Simply open `index.html` in a browser, or serve it locally:
```bash
python -m http.server 8000
# → http://localhost:8000
```

---

## 🗂️ Data Pipeline

```
Google Earth Engine
      │
      │  Export per-state stats (CSV) for each pollutant
      ▼
*_stats.csv  (ADM1_NAME, mean, .geo)
      │
      │  geo.py: rasterize polygons → GeoTIFF
      ▼
multi_pollutants.tif  (6-band raster, EPSG:4326)
      │
      │  nov.py: unit conversion + EPA AQI formula
      ▼
AQI_overall.tif  +  AQI_multi_pollutants.tif
      │
      │  aqivisual.py: colourmap + Folium
      ▼
AQI_map_India.html  +  AQI_overlay.png
      │
      │  state_aqi_summary.py: state aggregation
      ▼
data/aqi_data.json  →  index.html (dashboard)
```

---

## 📊 Dashboard Features

- **Interactive Folium map** clipped to India boundary
- **State ranking sidebar** with AQI scores and color coding
- **Pollutant breakdown** per selected state (NO₂, SO₂, CO, O₃, CH₄, HCHO)
- **Bar chart** — top 10 most polluted states
- **Comparative charts** — pollutant levels (top 5 states) + category distribution
- **Health advisories** — state-specific preventive measures

---

## 🔬 AQI Methodology

AQI is computed using the **US EPA standard formula**:

$$\text{AQI} = \frac{I_{high} - I_{low}}{C_{high} - C_{low}} \times (C - C_{low}) + I_{low}$$

where $C$ is the pollutant concentration and $I$/$C$ are the AQI/concentration breakpoints.

For the state-level dashboard, concentrations are scaled relative to the India-wide min/max range, preserving meaningful relative differences between states.

---

## 📦 Requirements

See `requirements.txt`:
```
rasterio>=1.3
numpy>=1.24
pandas>=2.0
geopandas>=0.13
folium>=0.14
shapely>=2.0
matplotlib>=3.7
Pillow>=10.0
```

---

## 🏫 Academic Context

**Minor Project** — Geospatial Analysis of Air Quality in India  
**Data Source** — Google Earth Engine, Sentinel-5P TROPOMI  
**Tools** — Python, rasterio, GeoPandas, Folium, Chart.js  

---

## 📄 License

MIT License — free to use, modify, and distribute with attribution.
