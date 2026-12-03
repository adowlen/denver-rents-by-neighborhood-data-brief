"""Pull the public source files for the Denver rents by ZIP brief (2026-12-02).

Downloads:
- Zillow ZORI ZIP-level all-homes (single-family + condo + multifamily,
  smoothed) CSV, files.zillowstatic.com. Zillow publishes no multifamily
  file at ZIP grain (the multifamily ZIP URL returns 404, checked
  2026-12-02), so the ZIP brief uses the all-homes series, the same
  cross-check series the parent brief (denver-rents-brief-2026-12-02)
  printed at metro grain.
- BLS CPI-U all items, U.S. city average, not seasonally adjusted
  (series CUUR0000SA0) via the BLS public API v2, two year ranges merged
  into one tidy CSV. Identical deflator to the parent brief.

The Denver permits and parcel side is NOT pulled here: it comes from the
locality stack warehouse layers (see code/extract_warehouse.py),
snapshot 2026-12-01.

Writes data/pull_log.json with URLs, pull time, byte counts, sha256.
"""
import hashlib
import json
import time
from datetime import datetime, timezone

import pandas as pd
import requests

PKG = "denver-rents-by-neighborhood-brief-2026-12-02"
ZORI_ZIP_URL = "https://files.zillowstatic.com/research/public_csvs/zori/Zip_zori_uc_sfrcondomfr_sm_month.csv"
BLS_URL = "https://api.bls.gov/publicAPI/v2/timeseries/data/CUUR0000SA0"
# Census Bureau TIGERweb, 2020 Census ZIP Code Tabulation Areas (layer 1 of
# PUMA_TAD_TAZ_UGA_ZCTA), queried on a Denver metro envelope. Used only to
# assign ZIPs to permits whose parcel record carries no situs ZIP (Route B
# in reviewer-notes.md); archived verbatim as pulled.
ZCTA_URL = "https://tigerweb.geo.census.gov/arcgis/rest/services/TIGERweb/PUMA_TAD_TAZ_UGA_ZCTA/MapServer/1/query"
ZCTA_ENVELOPE = "-105.25,39.45,-104.45,40.05"


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def download(url, path):
    r = requests.get(url, timeout=180)
    r.raise_for_status()
    with open(path, "wb") as f:
        f.write(r.content)
    return len(r.content)


def main():
    log = {"package": PKG, "pulled_at_utc": datetime.now(timezone.utc).isoformat(), "files": []}

    n = download(ZORI_ZIP_URL, "data/zori_zip_allhomes_raw.csv")
    log["files"].append({"path": "data/zori_zip_allhomes_raw.csv", "url": ZORI_ZIP_URL,
                         "bytes": n, "sha256": sha256_file("data/zori_zip_allhomes_raw.csv")})
    print("downloaded data/zori_zip_allhomes_raw.csv", n)

    params = {"where": "1=1", "geometry": ZCTA_ENVELOPE, "geometryType": "esriGeometryEnvelope",
              "inSR": "4326", "spatialRel": "esriSpatialRelIntersects",
              "outFields": "ZCTA5", "returnGeometry": "true", "f": "geojson"}
    r = requests.get(ZCTA_URL, params=params, timeout=120)
    r.raise_for_status()
    with open("data/zcta_denver_metro.geojson", "wb") as f:
        f.write(r.content)
    params_hu = {"where": "1=1", "geometry": ZCTA_ENVELOPE, "geometryType": "esriGeometryEnvelope",
                 "inSR": "4326", "spatialRel": "esriSpatialRelIntersects",
                 "outFields": "ZCTA5,HU100,POP100", "returnGeometry": "false", "f": "json"}
    rh = requests.get(ZCTA_URL, params=params_hu, timeout=120)
    rh.raise_for_status()
    with open("data/zcta_hu100.json", "wb") as f:
        f.write(rh.content)
    log["files"].append({"path": "data/zcta_hu100.json",
                          "url": ZCTA_URL + " (envelope " + ZCTA_ENVELOPE + ", outFields ZCTA5,HU100,POP100, no geometry)",
                          "bytes": len(rh.content), "sha256": sha256_file("data/zcta_hu100.json"),
                          "note": "2020 Census housing units (HU100) and population (POP100) per ZCTA; "
                                  "denominator for the Denver-share sensitivity"})
    print("downloaded data/zcta_hu100.json", len(rh.content))

    feats = r.json().get("features", [])
    log["files"].append({"path": "data/zcta_denver_metro.geojson",
                          "url": ZCTA_URL + " (envelope " + ZCTA_ENVELOPE + ", outFields ZCTA5, f=geojson)",
                          "bytes": len(r.content), "sha256": sha256_file("data/zcta_denver_metro.geojson"),
                          "note": "2020 Census ZCTA polygons intersecting the Denver metro envelope; "
                                  + str(len(feats)) + " features returned"})
    print("downloaded data/zcta_denver_metro.geojson", len(r.content), "features:", len(feats))

    rows = []
    missing = []
    for start, end in [(2015, 2020), (2021, 2026)]:
        r = requests.get(BLS_URL, params={"startyear": start, "endyear": end}, timeout=60)
        r.raise_for_status()
        payload = r.json()
        assert payload["status"] == "REQUEST_SUCCEEDED", payload["status"]
        for d in payload["Results"]["series"][0]["data"]:
            if d["period"] == "M13":  # annual average row, not a month
                continue
            try:
                value = float(d["value"])
            except (TypeError, ValueError):
                # BLS returns "-" for months it did not publish; record, never impute
                missing.append({"year": int(d["year"]), "month": int(d["period"][1:]), "raw": d["value"]})
                continue
            rows.append({
                "year": int(d["year"]),
                "month": int(d["period"][1:]),
                "cpi_u": value,
            })
        time.sleep(1)
    cpi = pd.DataFrame(rows).sort_values(["year", "month"]).drop_duplicates(["year", "month"])
    cpi.to_csv("data/cpi_u_raw.csv", index=False)
    log["files"].append({
        "path": "data/cpi_u_raw.csv",
        "url": BLS_URL + " (series CUUR0000SA0, ranges 2015-2020 and 2021-2026)",
        "bytes": len(cpi),
        "sha256": sha256_file("data/cpi_u_raw.csv"),
        "note": "rows are months; annual-average M13 rows excluded",
        "months_not_published_by_bls": missing,
    })
    print("cpi months:", len(cpi), cpi.iloc[0].to_dict(), cpi.iloc[-1].to_dict())

    with open("data/pull_log.json", "w") as f:
        json.dump(log, f, indent=1)
    print("pull log written")


if __name__ == "__main__":
    main()
