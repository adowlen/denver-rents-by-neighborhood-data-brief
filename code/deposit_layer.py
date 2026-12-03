"""Deposit the joined rents-by-ZIP table into the locality stack.

Run with the data venv python (has pyarrow):
  ~/workspace/tools/venv-data/bin/python code/deposit_layer.py

Stack build rule (locality-stack-strategy.md): every build deposits its
derived layers back into the warehouse with join rates recorded. Writes
stack/denver/layers/rents_permits_zip_2026_12.parquet (one row per
analysis ZIP: rents, real changes, permit counts both routes' coverage,
existing stock, commercial-service counts, Denver share of ZCTA units)
plus a sidecar JSON with provenance and join rates, and registers the
layer in stack/denver/manifest.json under derived_layers.
"""
import json
import os

import pandas as pd

STACK = os.path.expanduser(
    "~/workspace/goals/daily-civic-data-brief/hidden_files/stack/denver")
OUT = STACK + "/layers/rents_permits_zip_2026_12.parquet"
SIDECAR = STACK + "/layers/rents_permits_zip_2026_12.provenance.json"


def main():
    tab = pd.read_csv("data/rents_permits_by_zip.csv", dtype={"zip": str})
    stats = json.load(open("stats.json"))
    tab["brief"] = "denver-rents-by-neighborhood-brief-2026-12-02"
    tab.to_parquet(OUT, index=False)
    prov = {
        "layer": "rents_permits_zip_2026_12",
        "built_by": "denver-rents-by-neighborhood-brief-2026-12-02",
        "rows": int(len(tab)),
        "grain": "one row per analysis ZIP (usable ZORI series, at least 500 existing Denver units)",
        "sources": [
            "Zillow ZORI ZIP all-homes smoothed, pulled 2026-12-02 (package data/zori_zip_allhomes_raw.csv)",
            "BLS CPI-U CUUR0000SA0 (deflator, October 2026 dollars)",
            "stack layers/permits_clean.parquet snapshot 2026-12-01 (residential construction permits)",
            "stack joins/parcel_spine_v6.parquet (existing stock TOT_UNITS)",
            "Census TIGERweb 2020 ZCTA boundaries, pulled 2026-12-02 (geographic ZIP assignment)",
            "City and County of Denver commercial construction permit service, coverage check pull 2026-12-02",
        ],
        "join_rates": {
            "permits_headline_population": 9747,
            "permits_with_final_zip": 9743,
            "permit_zip_coverage": 0.9996,
            "route_agreement_all_permits": 0.9905,
            "route_agreement_headline_population": 0.9666,
            "parcels_with_final_zip_share": 1.0,
            "analysis_permits_included": stats["analysis_set"]["permits_in_analysis_zips"],
        },
    }
    with open(SIDECAR, "w") as f:
        json.dump(prov, f, indent=1)
    manifest_path = STACK + "/manifest.json"
    manifest = json.load(open(manifest_path))
    derived = manifest.setdefault("derived_layers", [])
    derived[:] = [d for d in derived if d.get("name") != "rents_permits_zip_2026_12"]
    derived.append({
        "name": "rents_permits_zip_2026_12",
        "title": "ZIP-level real rent change joined to permitted new buildings and existing stock, Denver, 2021 to 2026",
        "path": "layers/rents_permits_zip_2026_12.parquet",
        "provenance": "layers/rents_permits_zip_2026_12.provenance.json",
        "built_by": "denver-rents-by-neighborhood-brief-2026-12-02",
        "row_count": int(len(tab)),
    })
    with open(manifest_path, "w") as f:
        json.dump(manifest, f, indent=1)
    print("deposited", OUT, len(tab), "rows; manifest updated")


if __name__ == "__main__":
    main()
