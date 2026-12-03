# Sources - Denver Rents by ZIP Code brief, 2026-12-02

Six public sources plus the warehouse layers built from them. Every figure in the brief traces to one row of this table; derived figures are labeled derived in the brief.

## 1. Zillow ZORI at ZIP level (rents)
Zillow Observed Rent Index, ZIP file, all homes (single-family, condominium and multifamily combined), smoothed, pulled 2026-12-02 from files.zillowstatic.com (data/zori_zip_allhomes_raw.csv; sha256 in data/pull_log.json). No multifamily file exists at ZIP grain (the ZIP multifamily URL returns 404, checked 2026-12-02). Denver rows: Metro "Denver-Aurora-Lakewood, CO", 90 ZIP rows. Analysis ZIP codes are the 29 that pass the series and size rules in the brief's Methods.

| Figure in brief | Basis |
|---|---|
| Per-ZIP nominal rents, Oct 2021 and Oct 2026 (e.g. 80231: $1,513.52 to $1,471.63; 80202: $1,981.89 to $1,962.20) | ZORI ZIP all-homes, 2021-10-31 and 2026-10-31 columns |
| Real change range: -20.3% (80231) to -4.2% (80219); median ZIP -11.7% | ZORI ZIP deflated by CPI-U (source 2) to Oct 2026 dollars |
| Peak-to-latest: 80202 -22.4%, 80231 -21.7% | Each ZIP's own maximum deflated monthly value, Jan 2015 to Oct 2026 (Oct 2025 excluded, no deflator) vs Oct 2026 |

## 2. BLS CPI-U (inflation adjustment)
CPI for All Urban Consumers, all items, U.S. city average, not seasonally adjusted, series CUUR0000SA0, via the BLS public API v2, pulled 2026-12-02 (data/cpi_u_raw.csv). 141 months, January 2015 to October 2026; October 2025 was not published by BLS and is never imputed. Same deflator and same endpoint values as the parent Denver rents brief (October 2026: 337.511).

## 3. Denver residential construction permits (supply side)
City and County of Denver, ODC_DEV_RESIDENTIALCONSTPERMIT_P (ArcGIS), read from the Machine Readable locality stack permits layer, snapshot 2026-12-01 (layer sha256 and provenance in data/pull_log.json; extract at data/permits_extract.csv). Layer total 80,182 records. Brief population: active new-building permits issued January 1, 2021 to November 29, 2026: 9,747 citywide. The same population definition as the parent brief; the audit reproduces the parent's year counts exactly (2021: 2,343; 2022: 2,002; 2023: 1,887; 2024: 1,330; 2025: 1,309; 2026: 876).

| Figure in brief | Basis |
|---|---|
| Permits by ZIP (e.g. 80249: 1,311; 80212: 620; 80202: 0) | Population above, ZIP assigned per source 5 |
| Permits by neighborhood (Central Park 947; DIA 701; Gateway - Green Valley Ranch 671; West Colfax 632; Sunnyside 421; Berkeley 411; Washington Park 382) | Population above, grouped by the layer's NEIGHBORHOOD field; top 10 recorded in stats.json (neighborhood_permits_top10), full table at data/permits_by_neighborhood.csv |
| Companion brief's metro figure cited in the lede (multifamily real rent down 15.2%, Oct 2022 to Oct 2026) | Parent brief: Denver Rents (Machine Readable, 2026-12-02), ZORI multifamily deflated by CPI-U; different series from this brief's all-homes ZIP series, labeled as such in the lede |
| Permits per 1,000 existing homes (80249: 71.1; 80212: 70.3; 80238: 60.7) | ZIP permit count over ZIP existing stock (source 4) |

## 4. Denver parcel spine (existing stock and neighborhood crosswalk)
Assessor parcels joined to characteristics, warehouse joins layer parcel_spine_v6, snapshot 2026-12-01 (extract at data/parcel_stock_extract.csv; centroids at data/parcel_centroids.csv). 240,578 parcels; total-units field (TOT_UNITS) present on 92.0 percent of parcels and summing to 445,407 homes. Parcels with no recorded unit count enter no denominator.

| Figure in brief | Basis |
|---|---|
| Existing homes by ZIP (80204: 30,060; 80203: 25,358; 80202: 23,818) | TOT_UNITS summed over parcels assigned to the ZIP by location (source 5) |
| Neighborhood rent changes and their coverage (75 of 78 neighborhoods at 80 percent or better) | ZIP real changes weighted by parcel-record homes per neighborhood |
| ACS cross-check: spine vs ACS neighborhood units correlate 0.95; median ratio 1.09 | Warehouse ACS neighborhood units layer (ACS 2024 5-year, tract level, area-weighted) |

## 5. Census TIGERweb 2020 ZCTAs (ZIP geography)
Census Bureau TIGERweb service, 2020 Census ZIP Code Tabulation Areas, Denver metro envelope pull, 2026-12-02 (data/zcta_denver_metro.geojson; HU100 housing units at data/zcta_hu100.json). ZCTAs are the Census Bureau's approximation of USPS ZIP delivery areas. Permits carry Web Mercator coordinates; parcels carry WGS84 polygon geometry; both are located inside ZCTA polygons for the geographic ZIP assignment.

| Figure in brief | Basis |
|---|---|
| Permit ZIP coverage 99.96% (9,743 of 9,747); both-route agreement 96.7% on the headline population, 99.05% on all permits | Geographic assignment vs assessor situs ZIP (spine SITUS_ZIP via the permit's parcel key) |
| Denver share of ZIP housing (80014: about 12%; 80221: 19%; 80227: 27%; 80123: 32%) | Spine homes in the ZIP over the ZCTA's 2020 Census housing units (HU100) |

## 6. Denver commercial construction permits (coverage check only)
City and County of Denver, ODC_DEV_COMMERCIALCONSTPERMIT_P (ArcGIS, layer 317), queried 2026-12-02 (attributes at data/commercial_coverage_raw.json; counts in data/pull_log.json). New-building permits (CLASS "New Building") issued January 1, 2021 to November 29, 2026 with no cancellation recorded: 920. Permit numbers in this file use the COMMCON series and never overlap the residential file's RESCON series (verified: zero shared permit numbers). These permits are never in the headline population; they appear only in the coverage statement and in one sensitivity.

| Figure in brief | Basis |
|---|---|
| 920 commercial new-building permits; 80249: 366; 80202: 15; 80203: 12 | Query above; ZIP by location against source 5 polygons. 918 of the 920 fall inside the ZIP geography used here; the other two are addressed on Upper Bear Creek Road, outside it, and enter no ZIP count (stats.json sensitivity_commercial_added records the 918 it adds) |

## Derived figures
| Figure in brief | Basis |
|---|---|
| Spearman +0.40 (p = 0.03), Pearson +0.36 (p = 0.05), permits per 1,000 vs real change, 29 ZIPs | stats.json, recomputed independently in code/verify_independent.py |
| Quartile medians: top -10.9%, bottom -18.2%, gap 7.35 points | Ranked split of the 29 ZIPs by permit intensity, 7 per quartile |
| Counts-based correlation: Spearman +0.31 | Permit counts (not rates) vs real change |
| Starting-rent confounders: intensity vs Oct 2021 rent +0.49; starting rent vs change +0.11 | Pearson on the analysis table |
| Five sensitivities (early permit window 2021 to 2023 +0.40; situs-ZIP route +0.35; no downtown core +0.28; commercial added +0.41; Denver-dominant ZIPs +0.44) | stats.json sensitivity blocks, each recomputed from the same archived pulls |
| Late-window permit share (2,185 of 9,747, 22.4%, issued 2025 or 2026) | Population in source 3 grouped by issue year (2025: 1,309; 2026: 876) |
