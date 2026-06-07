"""
state_aqi_summary.py
─────────────────────
Reads all *_stats.csv files exported from Google Earth Engine,
computes per-state AQI from raw column-density values, and
outputs a clean JSON + CSV summary.

Output files:
  data/aqi_data.json   — used by the dashboard
  data/aqi_summary.csv — human-readable table

Usage:
  python scripts/state_aqi_summary.py
"""

import pandas as pd
import json
import glob
import os
from functools import reduce

# ── CONFIGURATION ─────────────────────────────────────────────────────────────
CSV_FOLDER   = "."
OUTPUT_JSON  = "data/aqi_data.json"
OUTPUT_CSV   = "data/aqi_summary.csv"
os.makedirs("data", exist_ok=True)

# ── 1. LOAD POLLUTANT CSVs ────────────────────────────────────────────────────
csv_files = glob.glob(os.path.join(CSV_FOLDER, "*_stats.csv"))
pollutants = [os.path.basename(f).split("_stats")[0].upper() for f in csv_files]

dfs = []
for file, name in zip(csv_files, pollutants):
    df = pd.read_csv(file, usecols=["ADM1_NAME", "mean"])
    df = df.groupby("ADM1_NAME")["mean"].mean().reset_index()
    df.rename(columns={"mean": name}, inplace=True)
    dfs.append(df)

merged = reduce(lambda a, b: pd.merge(a, b, on="ADM1_NAME", how="outer"), dfs)
merged = merged.fillna(merged.mean(numeric_only=True))
print(f"Loaded {len(merged)} states, pollutants: {pollutants}")

# ── 2. RELATIVE AQI SCALING ────────────────────────────────────────────────────
# Each pollutant is scaled from its India-wide min→max to [50, 200] AQI range.
# This preserves meaningful relative differences between states even when
# absolute units differ (mol/m², ppb) across sensors.
for col in pollutants:
    mn, mx = merged[col].min(), merged[col].max()
    if mx > mn:
        merged[f"{col}_score"] = ((merged[col] - mn) / (mx - mn) * 150 + 50).round(1)
    else:
        merged[f"{col}_score"] = 100.0

score_cols = [c for c in merged.columns if c.endswith("_score")]
merged["AQI"] = merged[score_cols].max(axis=1).round(0).astype(int)


def aqi_category(aqi: int) -> str:
    if aqi <= 50:   return "Good"
    if aqi <= 100:  return "Moderate"
    if aqi <= 150:  return "Unhealthy for Sensitive"
    if aqi <= 200:  return "Unhealthy"
    if aqi <= 300:  return "Very Unhealthy"
    return "Hazardous"


merged["Category"] = merged["AQI"].apply(aqi_category)
merged.sort_values("AQI", ascending=False, inplace=True)
merged.reset_index(drop=True, inplace=True)

# ── 3. BUILD OUTPUT RECORDS ───────────────────────────────────────────────────
records = []
for _, row in merged.iterrows():
    rec = {"state": row["ADM1_NAME"], "aqi": int(row["AQI"]), "category": row["Category"]}
    for p in pollutants:
        rec[p.lower()] = round(float(row[p]), 6)
    records.append(rec)

# ── 4. SAVE FILES ─────────────────────────────────────────────────────────────
with open(OUTPUT_JSON, "w") as f:
    json.dump(records, f, indent=2)

summary_df = pd.DataFrame([
    {"Rank": i+1, "State": r["state"], "AQI": r["aqi"], "Category": r["category"]}
    for i, r in enumerate(records)
])
summary_df.to_csv(OUTPUT_CSV, index=False)

print(f"\n✅  AQI summary saved:")
print(f"   JSON → {OUTPUT_JSON}")
print(f"   CSV  → {OUTPUT_CSV}")
print(f"\n{'Rank':4} {'State':25} {'AQI':6} Category")
print("─" * 60)
for r in records:
    print(f"{records.index(r)+1:4} {r['state']:25} {r['aqi']:6} {r['category']}")
