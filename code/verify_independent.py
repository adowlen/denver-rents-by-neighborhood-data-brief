"""Independent recomputation for the Denver rents by ZIP brief.

Run: python3 code/verify_independent.py

Standard library only, written from the definitions in
reviewer-notes.md without reading code/build_stats.py. Recomputes from
the archived raw files: the CPI deflator, every analysis ZIP's nominal
and real rent change, permit counts and existing stock per ZIP, the
Spearman rank correlation, and the quartile medians. Compares each to
stats.json and prints PASS or FAIL per figure.
"""
import csv
import json
import math
from collections import defaultdict

TOL_PCT = 0.0006   # fraction tolerance for percent changes
TOL_RHO = 0.002


def ranks(vals):
    order = sorted(range(len(vals)), key=lambda i: vals[i])
    r = [0.0] * len(vals)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and vals[order[j + 1]] == vals[order[i]]:
            j += 1
        avg = (i + j) / 2.0 + 1
        for k in range(i, j + 1):
            r[order[k]] = avg
        i = j + 1
    return r


def pearson(xs, ys):
    n = len(xs)
    mx = sum(xs) / n
    my = sum(ys) / n
    cov = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    vx = sum((x - mx) ** 2 for x in xs)
    vy = sum((y - my) ** 2 for y in ys)
    return cov / math.sqrt(vx * vy)


def median(vals):
    s = sorted(vals)
    n = len(s)
    return s[n // 2] if n % 2 else (s[n // 2 - 1] + s[n // 2]) / 2


def main():
    stats = json.load(open("stats.json"))
    fails = []

    def cmp(name, mine, theirs, tol):
        ok = abs(mine - theirs) <= tol
        print(("PASS " if ok else "FAIL ") + f"{name}: recomputed {mine} vs stats {theirs}")
        if not ok:
            fails.append(name)

    cpi = {}
    with open("data/cpi_u_raw.csv") as f:
        for row in csv.DictReader(f):
            cpi[(int(float(row["year"])), int(float(row["month"])))] = float(row["cpi_u"])
    latest_cpi = cpi[(2026, 10)]

    zori = {}
    with open("data/zori_zip_allhomes_raw.csv") as f:
        for row in csv.DictReader(f):
            if row["Metro"] == "Denver-Aurora-Lakewood, CO":
                zori[row["RegionName"].zfill(5)] = row

    assign = {}
    with open("data/permits_zip_assignments.csv") as f:
        for row in csv.DictReader(f):
            assign[row["OBJECTID"]] = row["zip_final"]

    counts = defaultdict(int)
    total_nb21 = 0
    with open("data/permits_extract.csv") as f:
        for row in csv.DictReader(f):
            if row["is_new_building"] != "True" or row["active"] != "True":
                continue
            if not ("2021-01-01" <= row["date"] <= "2026-11-29"):
                continue
            total_nb21 += 1
            z = assign.get(row["OBJECTID"])
            if z:
                counts[z] += 1
    cmp("citywide NB 2021-2026 total", total_nb21, stats["analysis_set"]["permits_citywide_2021_2026"], 0)

    pz = {}
    with open("data/parcel_zip_assignments.csv") as f:
        for row in csv.DictReader(f):
            pz[row["schednum"]] = row["zip_final"]
    stock = defaultdict(float)
    with open("data/parcel_centroids.csv") as f:
        for row in csv.DictReader(f):
            if row["TOT_UNITS"]:
                stock[pz[row["schednum"]]] += float(row["TOT_UNITS"])

    xs, ys = [], []
    for entry in stats["zip_table"]:
        z = entry["zip"]
        row = zori[z]
        nom21 = float(row["2021-10-31"])
        nom26 = float(row["2026-10-31"])
        real21 = nom21 / (cpi[(2021, 10)] / latest_cpi)
        real_change = (nom26 / real21) - 1.0
        cmp(f"{z} real change", round(real_change, 4), entry["real_change_frac"], TOL_PCT)
        cmp(f"{z} permits", counts[z], entry["permits_nb_2021_2026"], 0)
        cmp(f"{z} stock", stock[z], entry["existing_units"], 0.5)
        xs.append(counts[z] / stock[z] * 1000)
        ys.append(real_change)

    rho = pearson(ranks(xs), ranks(ys))
    cmp("spearman rho", round(rho, 3),
        stats["association_permits_per_1000_vs_real_change"]["spearman_rho"], TOL_RHO)
    r = pearson(xs, ys)
    cmp("pearson r", round(r, 3),
        stats["association_permits_per_1000_vs_real_change"]["pearson_r"], TOL_RHO)

    pairs = sorted(zip(xs, ys))
    n = len(pairs)
    q = n // 4
    cmp("bottom quartile median", round(median([p[1] for p in pairs[:q]]), 4),
        stats["quartiles_by_permits_per_1000"]["bottom_quartile_median_real_change_frac"], TOL_PCT)
    cmp("top quartile median", round(median([p[1] for p in pairs[n - q:]]), 4),
        stats["quartiles_by_permits_per_1000"]["top_quartile_median_real_change_frac"], TOL_PCT)

    print("VERIFY RESULT:", "ALL PASS" if not fails else f"FAILURES: {fails}")


if __name__ == "__main__":
    main()
