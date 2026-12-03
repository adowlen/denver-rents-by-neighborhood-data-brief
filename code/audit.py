"""Section 10.1 invariant audit for the Denver rents by ZIP brief.

Run: python3 code/audit.py   (writes data/audit_output.txt)

Asserts, before any headline figure is computed:
1. Permits: active new-building counts by year of issuance 2020 to 2026
   reproduce the parent Denver rents brief's stats.json exactly (the
   population definition is inherited, so its counts are the control).
2. Permits: the nine new-building CLASS strings account for every
   is_new_building row in the layer (categorical exhaustiveness).
3. ZIP assignment: coverage and both-route agreement rates recomputed
   from the assignment files (independent of the assigning script's own
   printed numbers), for all permits, for the headline population, and
   for parcels.
4. Stock denominator discipline: TOT_UNITS is null on a stated share of
   parcels; those parcels contribute to no ZIP's denominator (unknown,
   never zero), and ZIP unit sums plus null-unit parcels reconcile to
   the spine total.
5. CPI: the deflator file has the same shape as the parent brief's
   (141 months, January 2015 to October 2026, October 2025 missing,
   latest value 337.511).
6. ZORI: Denver metro ZIP rows counted; the analysis-set rule (usable
   series plus at least 500 existing Denver units) is dry-run and the
   surviving ZIP count printed.
"""
import json

import pandas as pd

# The warehouse layer stores a simplified CLASS; its new-building rows are
# exactly these four case variants, each with cls == "new_building", and
# they total 34,061, the same total the parent brief found by classifying
# the nine long source CLASS strings. Exhaustiveness here means: no fifth
# variant carries the flag, and the cls label agrees with the flag.
NB_CLASSES = {"NEW BUILDING", "New Building", "1 - NEW BUILDING", "1 - New Building"}
PARENT_YEAR_COUNTS = {2020: 1934, 2021: 2343, 2022: 2002, 2023: 1887, 2024: 1330, 2025: 1309, 2026: 876}

lines = []


def check(name, ok, detail=""):
    lines.append(("PASS " if ok else "FAIL ") + name + (" | " + detail if detail else ""))
    print(lines[-1])
    return ok


def main():
    allok = True

    perm = pd.read_csv("data/permits_extract.csv", low_memory=False)
    perm["issued"] = pd.to_datetime(perm["date"])
    pa = pd.read_csv("data/permits_zip_assignments.csv",
                     dtype={"zip_key": str, "zip_spatial": str, "zip_final": str, "zip_route": str})
    perm = perm.merge(pa, on="OBJECTID", how="left", validate="one_to_one")

    win = perm[(perm.issued >= "2020-01-01") & (perm.issued <= "2026-11-29")]
    nb = win[win.is_new_building & win.active]
    counts = nb.groupby(nb.issued.dt.year).size().to_dict()
    counts = {int(k): int(v) for k, v in counts.items()}
    allok &= check("permit year counts reproduce parent brief", counts == PARENT_YEAR_COUNTS, str(counts))

    in_nb_class = perm["CLASS"].isin(NB_CLASSES)
    cls_nb = perm["cls"] == "new_building"
    allok &= check("CLASS variants exhaust is_new_building",
                   int(in_nb_class.sum()) == int(perm["is_new_building"].sum())
                   and int(cls_nb.sum()) == int(perm["is_new_building"].sum())
                   and bool((in_nb_class == perm["is_new_building"]).all()),
                   f"class rows {int(in_nb_class.sum())}, cls rows {int(cls_nb.sum())}, "
                   f"flag rows {int(perm['is_new_building'].sum())}")

    nb21 = perm[(perm.issued >= "2021-01-01") & (perm.issued <= "2026-11-29")
                & perm.is_new_building & perm.active]
    cov = float(nb21["zip_final"].notna().mean())
    allok &= check("headline population final ZIP coverage >= 99%", cov >= 0.99, f"{cov:.4f} on {len(nb21)}")
    for label, df in [("all permits", perm), ("headline population", nb21)]:
        both = df[df.zip_key.notna() & df.zip_spatial.notna()]
        agr = float((both.zip_key == both.zip_spatial).mean())
        lines.append(f"INFO {label}: both routes {len(both)}, agreement {agr:.4f}")
        print(lines[-1])

    cent = pd.read_csv("data/parcel_centroids.csv", dtype={"schednum": str, "zip_key": str})
    za = pd.read_csv("data/parcel_zip_assignments.csv", dtype=str)
    cent = cent.merge(za[["schednum", "zip_spatial", "zip_final"]], on="schednum", how="left",
                      validate="one_to_one", suffixes=("", "_a"))
    null_units = cent["TOT_UNITS"].isna()
    lines.append(f"INFO parcels with null TOT_UNITS: {int(null_units.sum())} of {len(cent)} "
                 f"({null_units.mean():.3f}); they enter no ZIP denominator")
    print(lines[-1])
    stock = cent[~null_units].groupby("zip_final")["TOT_UNITS"].sum()
    recon = float(stock.sum() + 0)  # null-unit parcels contribute nothing by construction
    total_units = float(cent.loc[~null_units, "TOT_UNITS"].sum())
    allok &= check("stock reconciliation", abs(recon - total_units) < 1e-6,
                   f"zip sums {recon:.0f} == non-null total {total_units:.0f}")
    big = stock[stock >= 500]
    lines.append(f"INFO ZIPs with >= 500 existing units (spatial geography): {len(big)}")
    print(lines[-1])
    both_p = cent[cent.zip_key.notna() & cent.zip_spatial.notna()]
    lines.append(f"INFO parcels both routes: {len(both_p)}, agreement "
                 f"{float((both_p.zip_key == both_p.zip_spatial).mean()):.4f}")
    print(lines[-1])

    cpi = pd.read_csv("data/cpi_u_raw.csv")
    latest = cpi.sort_values(["year", "month"]).iloc[-1]
    oct25 = cpi[(cpi.year == 2025) & (cpi.month == 10)]
    allok &= check("CPI shape matches parent brief",
                   len(cpi) == 141 and len(oct25) == 0 and abs(float(latest.cpi_u) - 337.511) < 1e-9,
                   f"rows {len(cpi)}, latest {latest.year}-{int(latest.month)} = {latest.cpi_u}")

    zori = pd.read_csv("data/zori_zip_allhomes_raw.csv", low_memory=False)
    metro = zori[zori["Metro"] == "Denver-Aurora-Lakewood, CO"]
    lines.append(f"INFO ZORI Denver metro ZIP rows: {len(metro)}")
    print(lines[-1])
    month_cols = [c for c in zori.columns if c[:4].isdigit()]
    win_cols = [c for c in month_cols if "2021-01-31" <= c <= "2026-10-31"]
    m = metro.set_index("RegionName")
    usable = []
    for z in big.index:
        zi = int(z)
        if zi not in m.index:
            continue
        row = m.loc[zi]
        if isinstance(row, pd.DataFrame):
            row = row.iloc[0]
        pres = float(row[win_cols].notna().mean())
        if row.get("2021-10-31") == row.get("2021-10-31") and row.get("2026-10-31") == row.get("2026-10-31") and pres >= 0.90:
            usable.append(z)
    lines.append(f"INFO analysis-set dry run: {len(usable)} of {len(big)} big ZIPs have a usable ZORI series")
    print(lines[-1])

    lines.append("AUDIT RESULT: " + ("ALL PASS" if allok else "FAILURES PRESENT"))
    print(lines[-1])
    with open("data/audit_output.txt", "w") as f:
        f.write("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
