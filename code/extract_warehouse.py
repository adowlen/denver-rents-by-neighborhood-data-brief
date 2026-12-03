"""Extract the warehouse side for the Denver rents by ZIP brief (2026-12-02).

Run with the data venv python (has pyarrow):
  ~/workspace/tools/venv-data/bin/python code/extract_warehouse.py

Reads ONLY cleaned warehouse layers built on the 2026-12-01 snapshot:
- stack/denver/layers/permits_clean.parquet (80,182 rows)
- stack/denver/joins/parcel_spine_v6.parquet (240,578 rows)
- stack/denver/layers/acs_neighborhood_units.parquet (78 rows)

Writes:
- data/permits_extract.csv: every permit in the permits layer with the
  fields this brief uses plus zip5, the ZIP extracted (first five-digit
  sequence) from its parcel's situs ZIP in the spine, joined on the
  layer's schednum (13-character zero-padded assessor schedule number).
  zip5 is empty where the join fails or the parcel record carries no
  usable situs ZIP; the join rate is recorded in data/pull_log.json.
  Route B assignment for the empty rows lives in
  code/assign_zip_spatial.py.
- data/parcel_stock_extract.csv: one row per spine parcel with schednum,
  zip5, neighborhood, TOT_UNITS and current_units (the existing-stock
  denominators).
- data/acs_neighborhood_units_extract.csv: the ACS units layer verbatim.

Appends provenance (layer paths, sha256, row counts, join rate) to
data/pull_log.json under "warehouse".
"""
import hashlib
import json
import os
import struct

import pandas as pd

STACK = "/home/hatch/workspace/goals/daily-civic-data-brief/hidden_files/stack/denver"
PERMITS = STACK + "/layers/permits_clean.parquet"
SPINE = STACK + "/joins/parcel_spine_v6.parquet"
ACS = STACK + "/layers/acs_neighborhood_units.parquet"

PERMIT_COLS = ["OBJECTID", "PERMIT_NUM", "CLASS", "UNITS", "DATE_ISSUED", "DATE_RECEIVED",
               "FINAL_DATE", "date", "active", "cls", "is_new_building", "in_brief_window",
               "NEIGHBORHOOD", "VALUATION", "schednum", "match_method", "geom_x", "geom_y"]
SPINE_COLS = ["schednum", "SITUS_ZIP", "SITUS_CITY", "TOT_UNITS", "current_units", "neighborhood",
              "geometry_wkb"]


def wkb_centroid(wkb):
    """Vertex-average centroid of the first ring of a WKB polygon or
    multipolygon stored in WGS84 degrees (the spine's storage format,
    verified against known Denver coordinates). Returns (lon, lat) or
    (None, None) for missing or unexpected geometry."""
    if wkb is None or len(wkb) < 13:
        return None, None
    bo = "<" if wkb[0] == 1 else ">"
    typ = struct.unpack(bo + "I", wkb[1:5])[0]
    off = 5
    try:
        if typ == 6:  # MultiPolygon: step into the first polygon
            ngeo = struct.unpack(bo + "I", wkb[off:off + 4])[0]
            if ngeo < 1:
                return None, None
            off += 4 + 5  # count, then the sub-geometry's byte order + type
            typ = 3
        if typ != 3:
            return None, None
        nrings = struct.unpack(bo + "I", wkb[off:off + 4])[0]
        off += 4
        if nrings < 1:
            return None, None
        npts = struct.unpack(bo + "I", wkb[off:off + 4])[0]
        off += 4
        if npts < 3 or off + 16 * npts > len(wkb):
            return None, None
        sx = sy = 0.0
        for i in range(npts):
            x, y = struct.unpack(bo + "2d", wkb[off + 16 * i: off + 16 * i + 16])
            sx += x
            sy += y
        return sx / npts, sy / npts
    except struct.error:
        return None, None


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def zip5(series):
    # SITUS_ZIP is mostly ZIP or ZIP+4, but a minority of rows carry values
    # like "CO" or "CO 80-39" with no five-digit sequence at all. Extract the
    # first five-digit sequence; rows without one stay missing, never guessed.
    return series.astype("string").str.extract(r"(\d{5})", expand=False)


def main():
    spine = pd.read_parquet(SPINE, columns=SPINE_COLS)
    assert len(spine) == 240578, len(spine)
    assert spine["schednum"].is_unique, "spine schednum not unique"
    spine["zip5"] = zip5(spine["SITUS_ZIP"])
    cents = [wkb_centroid(w) for w in spine["geometry_wkb"]]
    cent = pd.DataFrame({
        "schednum": spine["schednum"].values,
        "lon": [c[0] for c in cents],
        "lat": [c[1] for c in cents],
        "TOT_UNITS": spine["TOT_UNITS"].values,
        "spine_neighborhood": spine["neighborhood"].values,
        "zip_key": spine["zip5"].values,
    })
    cent.to_csv("data/parcel_centroids.csv", index=False)
    print("parcel centroids:", cent["lon"].notna().sum(), "of", len(cent))
    spine_out = spine.drop(columns=["geometry_wkb"]).rename(columns={"neighborhood": "spine_neighborhood"})
    spine_out.to_csv("data/parcel_stock_extract.csv", index=False)

    permits = pd.read_parquet(PERMITS, columns=PERMIT_COLS)
    assert len(permits) == 80182, len(permits)
    zmap = spine.set_index("schednum")["zip5"]
    permits["zip5"] = permits["schednum"].map(zmap)
    permits.to_csv("data/permits_extract.csv", index=False)

    acs = pd.read_parquet(ACS)
    acs.to_csv("data/acs_neighborhood_units_extract.csv", index=False)

    joined = permits["zip5"].notna()
    entry = {
        "permits_layer": {"path": PERMITS, "rows": int(len(permits)), "sha256": sha256_file(PERMITS),
                          "source_snapshot_date": "2026-12-01"},
        "parcel_spine": {"path": SPINE, "rows": int(len(spine)), "sha256": sha256_file(SPINE)},
        "acs_neighborhood_units": {"path": ACS, "rows": int(len(acs)), "sha256": sha256_file(ACS)},
        "permit_zip_join": {
            "key": "permits.schednum -> spine.schednum, zip5 = first five digits of spine SITUS_ZIP",
            "permits_total": int(len(permits)),
            "permits_with_zip5": int(joined.sum()),
            "join_rate_all_permits": round(float(joined.mean()), 4),
        },
    }
    log_path = "data/pull_log.json"
    log = json.load(open(log_path)) if os.path.exists(log_path) else {}
    log["warehouse"] = entry
    with open(log_path, "w") as f:
        json.dump(log, f, indent=1)
    print("permits extract:", len(permits), "rows; zip join rate:", entry["permit_zip_join"]["join_rate_all_permits"])
    print("spine extract:", len(spine), "rows; acs:", len(acs), "rows")


if __name__ == "__main__":
    main()
