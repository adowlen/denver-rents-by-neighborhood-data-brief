"""Geographic ZIP assignment for the Denver rents by ZIP brief (2026-12-02).

Run with the system python3 (has matplotlib):
  python3 code/assign_zip_spatial.py

Two ZIP routes exist for this brief (see reviewer-notes.md for why):
Route A reads the ZIP from the parcel's assessor situs record via the
warehouse parcel spine (column zip5 in data/permits_extract.csv, column
zip_key in data/parcel_centroids.csv). Route B assigns the ZIP by
point-in-polygon against the Census 2020 ZCTA polygons archived at
data/zcta_denver_metro.geojson. Zillow assigns ZORI ZIPs by property
location, and the assessor situs ZIP is demonstrably not a location for
a concentrated set of far northeast parcels (situs 80202 or 80203 for
parcels physically inside the 80249 ZCTA), so the final ZIP is Route B
where a point exists and Route A otherwise. A sensitivity run with
Route A primary is computed in code/build_stats.py from the same files.

Permit coordinates in the layer are Web Mercator meters (EPSG:3857);
the conversion to longitude and latitude is the closed-form inverse
Mercator, no projection library needed. Parcel points are the vertex
average of each parcel polygon's first ring, computed in
code/extract_warehouse.py from the spine's WGS84 geometry. ZCTAs are
the Census Bureau's approximation of USPS ZIP delivery areas, not USPS
boundaries.

Writes:
- data/permits_zip_assignments.csv: OBJECTID, zip_key, zip_spatial,
  zip_final, zip_route.
- data/parcel_zip_assignments.csv: schednum, zip_key, zip_spatial,
  zip_final.
Prints the Route A / Route B agreement rates (the section 10.2 built-in
control) for all permits, for active new-building permits issued 2021
to 2026, and for parcels.
"""
import json
import math

import pandas as pd
from matplotlib.path import Path

R = 6378137.0


def to_lonlat(x, y):
    lon = math.degrees(x / R)
    lat = math.degrees(math.atan(math.sinh(y / R)))
    return lon, lat


def load_zctas(path):
    gj = json.load(open(path))
    out = []
    for feat in gj["features"]:
        z = feat["properties"]["ZCTA5"]
        geom = feat["geometry"]
        polys = []
        if geom["type"] == "Polygon":
            polys = [geom["coordinates"]]
        elif geom["type"] == "MultiPolygon":
            polys = geom["coordinates"]
        for poly in polys:
            for ring in poly:
                xs = [c[0] for c in ring]
                ys = [c[1] for c in ring]
                out.append({"zip": z, "path": Path(ring),
                            "bbox": (min(xs), min(ys), max(xs), max(ys))})
    return out


def assign(lon, lat, zctas):
    if lon is None or lat is None or pd.isna(lon) or pd.isna(lat):
        return None
    for z in zctas:
        x0, y0, x1, y1 = z["bbox"]
        if x0 <= lon <= x1 and y0 <= lat <= y1 and z["path"].contains_point((lon, lat)):
            return z["zip"]
    return None


def agreement(df, key_col="zip_key", spatial_col="zip_spatial"):
    both = df[df[key_col].notna() & df[spatial_col].notna()]
    if len(both) == 0:
        return 0, None
    return len(both), float((both[key_col] == both[spatial_col]).mean())


def main():
    zctas = load_zctas("data/zcta_denver_metro.geojson")
    print("zcta rings loaded:", len(zctas), "for", len({z['zip'] for z in zctas}), "zips")

    perm = pd.read_csv("data/permits_extract.csv", low_memory=False,
                       dtype={"zip5": str})
    spatial = []
    for x, y in zip(perm["geom_x"], perm["geom_y"]):
        if pd.isna(x) or pd.isna(y):
            spatial.append(None)
        else:
            lon, lat = to_lonlat(float(x), float(y))
            spatial.append(assign(lon, lat, zctas))
    perm["zip_spatial"] = spatial
    perm = perm.rename(columns={"zip5": "zip_key"})
    perm["zip_final"] = perm["zip_spatial"].fillna(perm["zip_key"])
    perm["zip_route"] = "none"
    perm.loc[perm["zip_spatial"].notna(), "zip_route"] = "spatial"
    perm.loc[perm["zip_spatial"].isna() & perm["zip_key"].notna(), "zip_route"] = "key"
    n, agr = agreement(perm)
    print("permits both routes:", n, "agreement:", round(agr, 4) if agr is not None else None)
    perm["issued"] = pd.to_datetime(perm["date"])
    nb21 = perm[(perm.issued >= "2021-01-01") & (perm.issued <= "2026-11-29")
                & (perm.is_new_building) & (perm.active)]
    n2, agr2 = agreement(nb21)
    print("NB active 2021-2026:", len(nb21),
          "final ZIP coverage:", round(float(nb21["zip_final"].notna().mean()), 4),
          "routes:", nb21["zip_route"].value_counts().to_dict(),
          "both-routes agreement:", round(agr2, 4), "on", n2)
    perm[["OBJECTID", "zip_key", "zip_spatial", "zip_final", "zip_route"]].to_csv(
        "data/permits_zip_assignments.csv", index=False)

    cent = pd.read_csv("data/parcel_centroids.csv", dtype={"zip_key": str, "schednum": str})
    cent["zip_spatial"] = [assign(lon, lat, zctas) for lon, lat in zip(cent["lon"], cent["lat"])]
    cent["zip_final"] = cent["zip_spatial"].fillna(cent["zip_key"])
    n3, agr3 = agreement(cent)
    print("parcels both routes:", n3, "agreement:", round(agr3, 4) if agr3 is not None else None,
          "final ZIP coverage:", round(float(cent["zip_final"].notna().mean()), 4))
    cent[["schednum", "zip_key", "zip_spatial", "zip_final"]].to_csv(
        "data/parcel_zip_assignments.csv", index=False)
    print("assignments written")


if __name__ == "__main__":
    main()
