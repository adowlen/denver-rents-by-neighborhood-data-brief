"""Coverage check: what the warehouse permits layer does not contain.

Run: python3 code/coverage_check.py

The warehouse permits layer is built from the City and County of
Denver's residential construction permit service only (stack manifest,
product housing_permits, source ODC_DEV_RESIDENTIALCONSTPERMIT_P).
Denver publishes commercial construction permits as a separate service
(ODC_DEV_COMMERCIALCONSTPERMIT_P, layer 317, same schema). This script
pulls the commercial service's new-construction permits issued in the
brief's window (January 1, 2021 to November 29, 2026, CANCEL null) and
counts them citywide, in the downtown core neighborhoods, and by ZCTA
(spatial assignment, same polygons as code/assign_zip_spatial.py), so
the brief can state the size and location of the layer's blind spot
instead of describing it in general terms.

The commercial counts are a coverage measurement only. They are never
merged into the brief's permit population, which stays the warehouse
layer's, identical to the parent Denver rents brief.

Writes data/commercial_coverage_raw.json (the pulled attributes) and
prints the counts; data/pull_log.json gains a coverage_check entry.
"""
import json
import math
import os

import requests
from matplotlib.path import Path

URL = ("https://services1.arcgis.com/zdB7qR0BtYrg0Xpl/ArcGIS/rest/services/"
       "ODC_DEV_COMMERCIALCONSTPERMIT_P/FeatureServer/317/query")
START_MS = 1609459200000   # 2021-01-01 UTC
END_MS = 1796255999000     # 2026-11-29 end of day UTC (approx; filtered again below)


def load_zctas(path):
    gj = json.load(open(path))
    out = []
    for feat in gj["features"]:
        z = feat["properties"]["ZCTA5"]
        geom = feat["geometry"]
        polys = [geom["coordinates"]] if geom["type"] == "Polygon" else geom["coordinates"]
        for poly in polys:
            for ring in poly:
                xs = [c[0] for c in ring]
                ys = [c[1] for c in ring]
                out.append({"zip": z, "path": Path(ring),
                            "bbox": (min(xs), min(ys), max(xs), max(ys))})
    return out


def assign(lon, lat, zctas):
    for z in zctas:
        x0, y0, x1, y1 = z["bbox"]
        if x0 <= lon <= x1 and y0 <= lat <= y1 and z["path"].contains_point((lon, lat)):
            return z["zip"]
    return None


def main():
    # The commercial service's CLASS vocabulary differs from the
    # residential service's: new buildings are CLASS = 'New Building'
    # (2,716 rows across all years, counted 2026-12-02 by group-by
    # query). 'Phased Construction' and the foundation classes are
    # counted separately in the output, not merged.
    # This service rejects epoch-millisecond date filters; DATE literals work.
    where = ("DATE_ISSUED >= DATE '2021-01-01' AND DATE_ISSUED < DATE '2026-11-30' "
             "AND CANCEL IS NULL AND CLASS IN ('New Building', 'Phased Construction', "
             "'Foundation Only/ Excavation', 'Foundation Only/Excavation')")
    feats = []
    offset = 0
    while True:
        params = {"where": where, "outFields": "CLASS,NEIGHBORHOOD,DATE_ISSUED,ADDRESS,PERMIT_NUM",
                  "returnGeometry": "true", "outSR": "4326", "f": "json",
                  "resultOffset": offset, "resultRecordCount": 2000,
                  "orderByFields": "OBJECTID"}
        r = requests.get(URL, params=params, timeout=120)
        r.raise_for_status()
        d = r.json()
        batch = d.get("features", [])
        feats.extend(batch)
        if not d.get("exceededTransferLimit") or not batch:
            break
        offset += len(batch)
    print("commercial new-construction permits pulled:", len(feats))
    with open("data/commercial_coverage_raw.json", "w") as f:
        json.dump(feats, f)

    zctas = load_zctas("data/zcta_denver_metro.geojson")
    import collections
    nb_feats = [ft for ft in feats if ft["attributes"].get("CLASS") == "New Building"]
    by_zip = collections.Counter()
    by_hood = collections.Counter()
    no_point = 0
    for ft in nb_feats:
        a = ft["attributes"]
        by_hood[a.get("NEIGHBORHOOD")] += 1
        g = ft.get("geometry") or {}
        if "x" not in g or not (-106.5 < g["x"] < -104.0):
            no_point += 1
            continue
        z = assign(g["x"], g["y"], zctas)
        by_zip[z] += 1
    downtown_hoods = {"CBD", "Union Station"}
    downtown = sum(v for k, v in by_hood.items() if k in downtown_hoods)
    result = {
        "service": "ODC_DEV_COMMERCIALCONSTPERMIT_P layer 317 (City and County of Denver)",
        "window": "DATE_ISSUED >= 2021-01-01 and < 2026-11-30 (service DATE literals), CANCEL null",
        "new_building_total": len(nb_feats),
        "new_building_downtown_core_CBD_plus_Union_Station_neighborhoods": downtown,
        "new_building_no_point_geometry": no_point,
        "new_building_by_zip_top": by_zip.most_common(12),
        "new_building_zip_80202": by_zip.get("80202", 0),
        "new_building_zip_80203": by_zip.get("80203", 0),
        "new_building_zip_80210": by_zip.get("80210", 0),
        "related_classes_in_window": collections.Counter(
            ft["attributes"].get("CLASS") for ft in feats).most_common(10),
    }
    print(json.dumps(result, indent=1))
    log_path = "data/pull_log.json"
    log = json.load(open(log_path)) if os.path.exists(log_path) else {}
    log["coverage_check"] = result
    with open(log_path, "w") as f:
        json.dump(log, f, indent=1)


if __name__ == "__main__":
    main()
