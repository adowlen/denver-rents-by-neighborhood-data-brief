"""Charts for the Denver rents by ZIP brief (2026-12-02).

Run: python3 code/make_charts.py

Every value plotted comes from data/rents_permits_by_zip.csv (written
by code/build_stats.py from stats.json's zip_table) or stats.json
directly. Charts:
1. charts/scatter_permits_vs_rent_change.png: permits per 1,000 existing
   units against real rent change, October 2021 to October 2026, with
   the extremes and exceptions labeled.
2. charts/quartile_medians.png: median real rent change in the bottom
   and top quartiles of permit intensity.
3. charts/ranked_zip_changes.png: all 29 ZIPs ranked by real change.
"""
import json

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

STEEL = "#38618c"
AMBER = "#e8a33d"
GREY = "#6b7280"


def main():
    tab = pd.read_csv("data/rents_permits_by_zip.csv", dtype={"zip": str})
    stats = json.load(open("stats.json"))
    tab["real_pct"] = tab.real_change_frac * 100

    # 1. Scatter
    fig, ax = plt.subplots(figsize=(9, 5.6))
    ax.scatter(tab.permits_per_1000_units, tab.real_pct, s=52, color=STEEL, zorder=3)
    label_zips = {"80249", "80212", "80210", "80202", "80203", "80231", "80216", "80219", "80238"}
    for r in tab.itertuples():
        if r.zip in label_zips:
            ax.annotate(r.zip, (r.permits_per_1000_units, r.real_pct),
                        textcoords="offset points", xytext=(6, 6), fontsize=9, color="#111827")
    med = stats["citywide_context"]["median_zip_real_change_frac"] * 100
    ax.axhline(med, color=GREY, lw=1, ls="--")
    ax.annotate(f"median ZIP: {med:.1f}%", (71.5, med), textcoords="offset points",
                xytext=(-118, 6), fontsize=9, color=GREY)
    ax.set_xlabel("Active new-building permits issued 2021 to 2026 per 1,000 existing homes")
    ax.set_ylabel("Real rent change, Oct 2021 to Oct 2026 (%)")
    ax.set_title("More permitted building, smaller real rent declines\nDenver ZIP codes, 29 ZIPs with usable rent series")
    ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig("charts/scatter_permits_vs_rent_change.png", dpi=200)
    plt.close(fig)

    # 2. Quartile medians
    q = stats["quartiles_by_permits_per_1000"]
    vals = [q["bottom_quartile_median_real_change_frac"] * 100,
            q["top_quartile_median_real_change_frac"] * 100]
    fig, ax = plt.subplots(figsize=(7.2, 4.6))
    bars = ax.bar(["Fewest permits per 1,000 homes\n(bottom quartile, 7 ZIPs)",
                   "Most permits per 1,000 homes\n(top quartile, 7 ZIPs)"],
                  vals, color=[GREY, STEEL], width=0.55)
    for b, v in zip(bars, vals):
        ax.annotate(f"{v:.1f}%", (b.get_x() + b.get_width() / 2, 0),
                    textcoords="offset points", xytext=(0, -24), ha="center",
                    fontsize=12, color="white", fontweight="bold")
    ax.set_ylabel("Median real rent change, Oct 2021 to Oct 2026 (%)")
    ax.set_title("Median real rent change by permit intensity quartile")
    ax.grid(axis="y", alpha=0.3)
    ax.set_axisbelow(True)
    fig.tight_layout()
    fig.savefig("charts/quartile_medians.png", dpi=200)
    plt.close(fig)

    # 3. Ranked ZIP changes
    ranked = tab.sort_values("real_pct", ascending=False)
    colors = [AMBER if z in ("80231", "80202", "80216") else STEEL for z in ranked.zip]
    fig, ax = plt.subplots(figsize=(8.6, 8.8))
    ax.barh(ranked.zip, ranked.real_pct, color=colors)
    ax.set_xlim(-22.5, 0)
    for yv, v in zip(range(len(ranked)), ranked.real_pct):
        ax.annotate(f"{v:.1f}%", (v, yv), textcoords="offset points", xytext=(-34, -4),
                    fontsize=8.5, color="#111827")
    ax.set_xlabel("Real rent change, Oct 2021 to Oct 2026 (%)")
    ax.set_title("Real rent change by ZIP code, steepest decline first")
    ax.grid(axis="x", alpha=0.3)
    ax.set_axisbelow(True)
    fig.tight_layout()
    fig.savefig("charts/ranked_zip_changes.png", dpi=200)
    plt.close(fig)
    print("charts written")


if __name__ == "__main__":
    main()
