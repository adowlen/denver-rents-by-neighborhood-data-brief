"""Headline statistics for the Denver rents by ZIP brief (2026-12-02).

Run: python3 code/build_stats.py

Reads the archived pulls and extracts (data/zori_zip_allhomes_raw.csv,
data/cpi_u_raw.csv, data/permits_extract.csv,
data/permits_zip_assignments.csv, data/parcel_centroids.csv,
data/parcel_zip_assignments.csv, data/acs_neighborhood_units_extract.csv)
and writes:
- stats.json: every figure the brief prints.
- data/rents_permits_by_zip.csv: the analysis-set table (the deposit
  source for the warehouse layer).
- data/permits_by_neighborhood.csv: the neighborhood table.
- data/neighborhood_rents.csv: neighborhood rent changes where the
  ZIP crosswalk supports them.

Definitions (recorded before analysis in reviewer-notes.md): ZIP rents
are ZORI all-homes smoothed at ZIP grain (no multifamily file exists at
ZIP grain); real means CPI-U deflated to October 2026 dollars with the
parent brief's deflator; permits are active new-building permits issued
January 1, 2021 to November 29, 2026 (permitted buildings, not units),
ZIP from data/permits_zip_assignments.csv zip_final (geographic route
primary); existing stock is the parcel spine's TOT_UNITS summed over
parcels assigned to the ZIP by the same geographic route. A ZIP enters
the analysis set with a usable ZORI series (values at October 2021 and
October 2026, at least 90 percent of months present January 2021 to
October 2026) and at least 500 existing Denver units. No causal claim
is computed anywhere in this script; every output is an association or
a level.
"""
import json

import numpy as np
import pandas as pd
from scipy import stats as sstats

BASE = "2021-10-31"
LATEST = "2026-10-31"
WIN_START, WIN_END = "2021-01-01", "2026-11-29"


def pct(new, old):
    return float(new / old - 1.0)


def main():
    cpi = pd.read_csv("data/cpi_u_raw.csv")
    cpi_map = {(int(r.year), int(r.month)): float(r.cpi_u) for r in cpi.itertuples()}

    def deflate(value, col):
        # October 2025 has no published CPI-U (the parent brief documents
        # the same gap), so that month has no deflator and is excluded
        # from the real series rather than interpolated.
        y, m = int(col[:4]), int(col[5:7])
        if (y, m) not in cpi_map:
            return None
        return value / (cpi_map[(y, m)] / cpi_map[(2026, 10)])

    zori = pd.read_csv("data/zori_zip_allhomes_raw.csv", low_memory=False)
    metro = zori[zori["Metro"] == "Denver-Aurora-Lakewood, CO"].copy()
    metro["zip"] = metro["RegionName"].astype(int).astype(str)
    month_cols = [c for c in zori.columns if c[:4].isdigit()]
    win_cols = [c for c in month_cols if "2021-01-31" <= c <= "2026-10-31"]
    zmap = metro.set_index("zip")

    cent = pd.read_csv("data/parcel_centroids.csv", dtype={"schednum": str, "zip_key": str})
    za = pd.read_csv("data/parcel_zip_assignments.csv", dtype=str)
    cent = cent.merge(za[["schednum", "zip_spatial", "zip_final"]], on="schednum",
                      how="left", validate="one_to_one")
    stock = cent.groupby("zip_final")["TOT_UNITS"].sum(min_count=1)
    stock_key = cent.groupby("zip_key")["TOT_UNITS"].sum(min_count=1)

    perm = pd.read_csv("data/permits_extract.csv", low_memory=False)
    pa = pd.read_csv("data/permits_zip_assignments.csv",
                     dtype={"zip_key": str, "zip_spatial": str, "zip_final": str, "zip_route": str})
    perm = perm.merge(pa, on="OBJECTID", how="left", validate="one_to_one")
    perm["issued"] = pd.to_datetime(perm["date"])
    nb = perm[perm.is_new_building & perm.active]
    nb21 = nb[(nb.issued >= WIN_START) & (nb.issued <= WIN_END)]
    nb20 = nb[(nb.issued >= "2020-01-01") & (nb.issued <= WIN_END)]

    def usable(z):
        if z not in zmap.index:
            return False
        row = zmap.loc[z]
        if isinstance(row, pd.DataFrame):
            row = row.iloc[0]
        if pd.isna(row.get(BASE)) or pd.isna(row.get(LATEST)):
            return False
        return float(row[win_cols].notna().mean()) >= 0.90

    big_zips = sorted(stock[stock >= 500].index)
    analysis, dropped = [], []
    for z in big_zips:
        if usable(z):
            analysis.append(z)
        else:
            dropped.append({"zip": z, "existing_units": int(stock[z]),
                            "permits_nb_2021_2026": int((nb21.zip_final == z).sum()),
                            "reason": "no usable ZORI series under the stated rule"})

    rows = []
    for z in analysis:
        row = zmap.loc[z]
        if isinstance(row, pd.DataFrame):
            row = row.iloc[0]
        nom21, nom26 = float(row[BASE]), float(row[LATEST])
        real21 = deflate(nom21, BASE)
        real26 = deflate(nom26, LATEST)
        real_series = {c: d for c in month_cols if pd.notna(row[c])
                       for d in [deflate(float(row[c]), c)] if d is not None}
        peak_col = max(real_series, key=real_series.get)
        cnt21 = int((nb21.zip_final == z).sum())
        cnt20 = int((nb20.zip_final == z).sum())
        units = float(stock[z])
        rows.append({
            "zip": z,
            "existing_units": int(units),
            "rent_oct2021_nominal": round(nom21, 2),
            "rent_oct2026_nominal": round(nom26, 2),
            "rent_oct2021_real_oct2026_dollars": round(real21, 2),
            "rent_oct2026_real": round(real26, 2),
            "nominal_change_frac": round(pct(nom26, nom21), 4),
            "real_change_frac": round(pct(real26, real21), 4),
            "real_peak_month": peak_col[:7],
            "real_peak_rent_oct2026_dollars": round(real_series[peak_col], 2),
            "real_change_peak_to_latest_frac": round(pct(real26, real_series[peak_col]), 4),
            "permits_nb_2021_2026": cnt21,
            "permits_nb_2020_2026": cnt20,
            "permits_per_1000_units": round(cnt21 / units * 1000, 2),
        })
    tab = pd.DataFrame(rows).sort_values("zip")
    tab.to_csv("data/rents_permits_by_zip.csv", index=False)

    x = tab["permits_per_1000_units"]
    y = tab["real_change_frac"]
    pear = sstats.pearsonr(x, y)
    spear = sstats.spearmanr(x, y)
    pear_levels = sstats.pearsonr(tab["permits_nb_2021_2026"], y)
    spear_levels = sstats.spearmanr(tab["permits_nb_2021_2026"], y)
    start_rent = tab["rent_oct2021_real_oct2026_dollars"]
    conf_start = sstats.pearsonr(start_rent, y)
    conf_intensity_start = sstats.pearsonr(x, start_rent)

    ranked = tab.sort_values("permits_per_1000_units").reset_index(drop=True)
    n = len(ranked)
    q = n // 4
    bottom = ranked.iloc[:q]
    top = ranked.iloc[n - q:]
    quartiles = {
        "quartile_size": int(q),
        "bottom_quartile_median_real_change_frac": round(float(bottom.real_change_frac.median()), 4),
        "top_quartile_median_real_change_frac": round(float(top.real_change_frac.median()), 4),
        "bottom_quartile_zips": bottom.zip.tolist(),
        "top_quartile_zips": top.zip.tolist(),
        "gap_percentage_points": round(float((top.real_change_frac.median()
                                              - bottom.real_change_frac.median()) * 100), 2),
    }

    med_change = float(y.median())
    # Exceptions are stated against the measured association (whichever
    # direction it runs): top-quartile builders whose rents fell more
    # than the median ZIP, and bottom-quartile builders whose rents fell
    # less. The steepest and shallowest ZIPs overall are printed too.
    hi = tab[tab.zip.isin(quartiles["top_quartile_zips"]) & (tab.real_change_frac < med_change)]
    lo = tab[tab.zip.isin(quartiles["bottom_quartile_zips"]) & (tab.real_change_frac > med_change)]
    exceptions = {
        "median_real_change_frac": round(med_change, 4),
        "high_building_steep_decline": [
            {"zip": r.zip, "permits_per_1000_units": r.permits_per_1000_units,
             "real_change_frac": r.real_change_frac} for r in hi.itertuples()],
        "low_building_shallow_decline": [
            {"zip": r.zip, "permits_per_1000_units": r.permits_per_1000_units,
             "real_change_frac": r.real_change_frac} for r in lo.itertuples()],
        "steepest_decline_zip": {"zip": tab.loc[y.idxmin(), "zip"],
                                 "real_change_frac": round(float(y.min()), 4)},
        "shallowest_decline_zip": {"zip": tab.loc[y.idxmax(), "zip"],
                                   "real_change_frac": round(float(y.max()), 4)},
    }

    # Sensitivity: downtown-core ZIPs removed (their warehouse-layer
    # counts are the thinnest relative to the commercial service).
    nodt = tab[~tab.zip.isin(["80202", "80203"])]
    sp_nd = sstats.spearmanr(nodt.permits_per_1000_units, nodt.real_change_frac)
    pe_nd = sstats.pearsonr(nodt.permits_per_1000_units, nodt.real_change_frac)
    ndr = nodt.sort_values("permits_per_1000_units").reset_index(drop=True)
    nq = len(ndr) // 4
    sensitivity_no_downtown = {
        "excluded_zips": ["80202", "80203"],
        "zips": int(len(nodt)),
        "spearman_rho": round(float(sp_nd.statistic), 3),
        "pearson_r": round(float(pe_nd.statistic), 3),
        "bottom_quartile_median_real_change_frac": round(float(ndr.iloc[:nq].real_change_frac.median()), 4),
        "top_quartile_median_real_change_frac": round(float(ndr.iloc[len(ndr) - nq:].real_change_frac.median()), 4),
    }

    # Sensitivity: commercial-service new-building permits added to each
    # ZIP's count (spatial ZIP from the archived coverage pull; the two
    # services' permit numbers never overlap, verified in the package).
    from matplotlib.path import Path as MplPath
    gj = json.load(open("data/zcta_denver_metro.geojson"))
    rings = []
    for feat in gj["features"]:
        z = feat["properties"]["ZCTA5"]
        geom = feat["geometry"]
        polys = [geom["coordinates"]] if geom["type"] == "Polygon" else geom["coordinates"]
        for poly in polys:
            for ring in poly:
                xs = [c[0] for c in ring]
                ys = [c[1] for c in ring]
                rings.append((z, MplPath(ring), (min(xs), min(ys), max(xs), max(ys))))

    def zcta_of(lon, lat):
        for z, path, (x0, y0, x1, y1) in rings:
            if x0 <= lon <= x1 and y0 <= lat <= y1 and path.contains_point((lon, lat)):
                return z
        return None

    comm = json.load(open("data/commercial_coverage_raw.json"))
    comm_counts = {}
    for ft in comm:
        if ft["attributes"].get("CLASS") != "New Building":
            continue
        g = ft.get("geometry") or {}
        if "x" not in g:
            continue
        z = zcta_of(g["x"], g["y"])
        if z:
            comm_counts[z] = comm_counts.get(z, 0) + 1
    tab["permits_commercial_nb_2021_2026"] = tab.zip.map(comm_counts).fillna(0).astype(int)
    tab.to_csv("data/rents_permits_by_zip.csv", index=False)
    aug = (tab.permits_nb_2021_2026 + tab.permits_commercial_nb_2021_2026) / tab.existing_units * 1000
    sp_a = sstats.spearmanr(aug, tab.real_change_frac)
    pe_a = sstats.pearsonr(aug, tab.real_change_frac)
    ar = pd.DataFrame({"aug": aug, "chg": tab.real_change_frac}).sort_values("aug").reset_index(drop=True)
    aq = len(ar) // 4
    sensitivity_commercial = {
        "commercial_new_building_permits_added": int(sum(comm_counts.values())),
        "spearman_rho": round(float(sp_a.statistic), 3),
        "pearson_r": round(float(pe_a.statistic), 3),
        "bottom_quartile_median_real_change_frac": round(float(ar.iloc[:aq].chg.median()), 4),
        "top_quartile_median_real_change_frac": round(float(ar.iloc[len(ar) - aq:].chg.median()), 4),
    }

    # Sensitivity: assessor situs ZIP (Route A) primary for permits and stock.
    cnt_key = nb21[nb21.zip_key.notna()].groupby("zip_key").size()
    sens_rows = []
    for r in tab.itertuples():
        if r.zip in stock_key.index and r.zip in cnt_key.index:
            sens_rows.append({"zip": r.zip, "per1000_key": cnt_key[r.zip] / float(stock_key[r.zip]) * 1000,
                              "real_change_frac": r.real_change_frac})
    sens = pd.DataFrame(sens_rows)
    sp_s = sstats.spearmanr(sens.per1000_key, sens.real_change_frac)
    pe_s = sstats.pearsonr(sens.per1000_key, sens.real_change_frac)
    sens_ranked = sens.sort_values("per1000_key").reset_index(drop=True)
    sq = len(sens_ranked) // 4
    sensitivity = {
        "route": "assessor situs ZIP primary (permits and stock)",
        "zips": int(len(sens)),
        "permit_coverage_of_headline_population": round(float(nb21.zip_key.notna().mean()), 4),
        "spearman_rho": round(float(sp_s.statistic), 3),
        "pearson_r": round(float(pe_s.statistic), 3),
        "bottom_quartile_median_real_change_frac": round(float(sens_ranked.iloc[:sq].real_change_frac.median()), 4),
        "top_quartile_median_real_change_frac": round(float(sens_ranked.iloc[len(sens_ranked) - sq:].real_change_frac.median()), 4),
    }

    # Sensitivity: ZIPs where Denver holds at least half the housing.
    # ZORI prices the whole ZIP; for border ZIPs most of that housing is
    # in another city. Denver share uses the parcel spine's unit count
    # against the ZCTA's 2020 Census housing units (HU100, pulled from
    # the same TIGERweb layer and archived at data/zcta_hu100.json).
    hu = {}
    for feat in json.load(open("data/zcta_hu100.json"))["features"]:
        hu[feat["attributes"]["ZCTA5"]] = feat["attributes"]["HU100"]
    tab["zcta_hu100_2020"] = tab.zip.map(hu)
    tab["denver_share_of_zcta_units"] = (tab.existing_units / tab.zcta_hu100_2020).round(3)
    tab.to_csv("data/rents_permits_by_zip.csv", index=False)
    dom = tab[tab.denver_share_of_zcta_units >= 0.5]
    sp_d = sstats.spearmanr(dom.permits_per_1000_units, dom.real_change_frac)
    pe_d = sstats.pearsonr(dom.permits_per_1000_units, dom.real_change_frac)
    dr = dom.sort_values("permits_per_1000_units").reset_index(drop=True)
    dq = len(dr) // 4
    sensitivity_denver_dominant = {
        "rule": "Denver spine units at least 50 percent of the ZCTA's 2020 Census housing units",
        "zips": int(len(dom)),
        "excluded_zips": sorted(set(tab.zip) - set(dom.zip)),
        "spearman_rho": round(float(sp_d.statistic), 3),
        "pearson_r": round(float(pe_d.statistic), 3),
        "bottom_quartile_median_real_change_frac": round(float(dr.iloc[:dq].real_change_frac.median()), 4),
        "top_quartile_median_real_change_frac": round(float(dr.iloc[len(dr) - dq:].real_change_frac.median()), 4),
    }

    # Sensitivity: early permit window only. Permits issued in 2025 and
    # 2026 describe buildings mostly not yet open by the October 2026
    # rent endpoint; this run rebuilds intensity from permits issued
    # 2021 to 2023 only, so the exposure predates most of the outcome.
    nb_early = nb[(nb.issued >= "2021-01-01") & (nb.issued <= "2023-12-31")]
    cnt_early = nb_early.groupby("zip_final").size()
    tab["permits_nb_2021_2023"] = tab.zip.map(cnt_early).fillna(0).astype(int)
    tab["permits_per_1000_2021_2023"] = (tab.permits_nb_2021_2023 / tab.existing_units * 1000).round(2)
    tab.to_csv("data/rents_permits_by_zip.csv", index=False)
    sp_e = sstats.spearmanr(tab.permits_per_1000_2021_2023, tab.real_change_frac)
    pe_e = sstats.pearsonr(tab.permits_per_1000_2021_2023, tab.real_change_frac)
    er = tab.sort_values("permits_per_1000_2021_2023").reset_index(drop=True)
    eq = len(er) // 4
    sensitivity_early_window = {
        "permit_window": "2021-01-01 to 2023-12-31",
        "permits_in_window": int(len(nb_early)),
        "spearman_rho": round(float(sp_e.statistic), 3),
        "pearson_r": round(float(pe_e.statistic), 3),
        "bottom_quartile_median_real_change_frac": round(float(er.iloc[:eq].real_change_frac.median()), 4),
        "top_quartile_median_real_change_frac": round(float(er.iloc[len(er) - eq:].real_change_frac.median()), 4),
    }

    # Neighborhood view.
    nbh = nb21[nb21.NEIGHBORHOOD.notna()].groupby("NEIGHBORHOOD").size().rename("permits_nb_2021_2026")
    acs = pd.read_csv("data/acs_neighborhood_units_extract.csv")
    acs = acs.set_index("neighborhood")
    spine_units = cent.groupby("spine_neighborhood")["TOT_UNITS"].sum(min_count=1)
    ntab = pd.DataFrame({"permits_nb_2021_2026": nbh})
    ntab["acs_units"] = acs["acs_units_2020_2024"]
    ntab["spine_units"] = spine_units
    ntab["permits_per_1000_acs_units"] = (ntab.permits_nb_2021_2026 / ntab.acs_units * 1000).round(2)
    ntab = ntab.sort_values("permits_nb_2021_2026", ascending=False)
    ntab.to_csv("data/permits_by_neighborhood.csv")
    both_units = ntab.dropna(subset=["acs_units", "spine_units"])
    units_check = {
        "neighborhoods_compared": int(len(both_units)),
        "pearson_acs_vs_spine_units": round(float(sstats.pearsonr(both_units.acs_units, both_units.spine_units).statistic), 3),
        "median_ratio_spine_to_acs": round(float((both_units.spine_units / both_units.acs_units).median()), 3),
    }

    # Neighborhood rents via the spine ZIP crosswalk (unit-weighted).
    real_by_zip = dict(zip(tab.zip, tab.real_change_frac))
    cent_a = cent[cent.spine_neighborhood.notna() & cent.zip_final.notna() & cent.TOT_UNITS.notna()].copy()
    cent_a["in_analysis"] = cent_a.zip_final.isin(real_by_zip)
    cov = cent_a.groupby("spine_neighborhood").agg(
        units_total=("TOT_UNITS", "sum"), units_covered=("TOT_UNITS", lambda s: 0))
    covered = cent_a[cent_a.in_analysis].groupby("spine_neighborhood")["TOT_UNITS"].sum()
    cov["units_covered"] = covered
    cov["units_covered"] = cov["units_covered"].fillna(0)
    cov["coverage"] = cov.units_covered / cov.units_total
    cent_a["w_change"] = cent_a.zip_final.map(real_by_zip) * cent_a.TOT_UNITS
    wsum = cent_a[cent_a.in_analysis].groupby("spine_neighborhood")["w_change"].sum()
    cov["weighted_real_change_frac"] = (wsum / cov.units_covered).round(4)
    keep = cov[cov.coverage >= 0.80].sort_values("weighted_real_change_frac")
    keep.to_csv("data/neighborhood_rents.csv")
    neighborhood_rents = {
        "neighborhoods_with_80pct_coverage": int(len(keep)),
        "of_neighborhoods": int(cent_a.spine_neighborhood.nunique()),
        "steepest_decline": [{"neighborhood": i, "weighted_real_change_frac": float(r.weighted_real_change_frac),
                              "coverage": round(float(r.coverage), 3)} for i, r in keep.head(5).iterrows()],
        "smallest_decline": [{"neighborhood": i, "weighted_real_change_frac": float(r.weighted_real_change_frac),
                              "coverage": round(float(r.coverage), 3)} for i, r in keep.tail(5).iloc[::-1].iterrows()],
    }

    stats_out = {
        "series": "ZORI all-homes smoothed, ZIP level, Denver-Aurora-Lakewood metro rows",
        "deflator": "BLS CPI-U CUUR0000SA0, October 2026 dollars, same as parent brief",
        "permit_population": "active new-building permits issued 2021-01-01 to 2026-11-29, permitted buildings not units",
        "analysis_set": {
            "zips": int(len(tab)),
            "rule": "usable ZORI series and at least 500 existing Denver units (parcel spine TOT_UNITS, geographic ZIP)",
            "dropped_big_zips": dropped,
            "permits_in_analysis_zips": int(tab.permits_nb_2021_2026.sum()),
            "permits_citywide_2021_2026": int(len(nb21)),
            "existing_units_in_analysis_zips": int(tab.existing_units.sum()),
        },
        "association_permits_per_1000_vs_real_change": {
            "pearson_r": round(float(pear.statistic), 3), "pearson_p": round(float(pear.pvalue), 4),
            "spearman_rho": round(float(spear.statistic), 3), "spearman_p": round(float(spear.pvalue), 4),
        },
        "association_permit_counts_vs_real_change": {
            "pearson_r": round(float(pear_levels.statistic), 3),
            "spearman_rho": round(float(spear_levels.statistic), 3),
        },
        "confounder_starting_rent": {
            "pearson_start_rent_vs_real_change": round(float(conf_start.statistic), 3),
            "pearson_intensity_vs_start_rent": round(float(conf_intensity_start.statistic), 3),
        },
        "quartiles_by_permits_per_1000": quartiles,
        "exceptions": exceptions,
        "sensitivity_key_route": sensitivity,
        "sensitivity_no_downtown_core": sensitivity_no_downtown,
        "sensitivity_commercial_added": sensitivity_commercial,
        "sensitivity_denver_dominant_zips": sensitivity_denver_dominant,
        "sensitivity_early_window": sensitivity_early_window,
        "citywide_context": {
            "median_zip_real_change_frac": round(med_change, 4),
            "zip_real_change_min_frac": round(float(y.min()), 4),
            "zip_real_change_max_frac": round(float(y.max()), 4),
            "zips_with_real_decline": int((y < 0).sum()),
            "zips_with_real_increase": int((y > 0).sum()),
        },
        "neighborhood_units_check": units_check,
        "neighborhood_permits_top10": [
            {"neighborhood": i, "permits_nb_2021_2026": int(r.permits_nb_2021_2026)}
            for i, r in ntab.head(10).iterrows()],
        "neighborhood_rents": neighborhood_rents,
        "zip_table": rows,
    }
    with open("stats.json", "w") as f:
        json.dump(stats_out, f, indent=1)
    print(json.dumps({k: stats_out[k] for k in
                      ["analysis_set", "association_permits_per_1000_vs_real_change",
                       "quartiles_by_permits_per_1000", "citywide_context"]}, indent=1))


if __name__ == "__main__":
    main()
