# Denver Rents by ZIP Code - a Machine Readable data brief (2026-12-02)

The neighborhood sequel to the Denver rents brief. It joins ZIP-level Zillow ZORI rents (all homes, CPI-deflated) to the City and County of Denver's residential new-building permits and assessor parcel stock, and asks whether the ZIP codes that permitted the most new buildings between 2021 and 2026 saw the biggest real rent declines. Headline results: all 29 measurable ZIP codes fell in real terms (median 11.7 percent); the pattern runs opposite to the supply-side expectation, with the highest-permitting quartile's median decline at 10.9 percent against 18.2 percent for the lowest-permitting quartile (rank correlation +0.40); the direction holds in all five sensitivity runs computed (early permit window only, situs-ZIP assignment, downtown core removed, commercial permits added, Denver-dominant ZIP codes only), including adding the city's separate commercial permit file, which the warehouse record does not contain (920 new-building permits, counted in a coverage check).

## Contents
- `brief-draft.md` - the brief.
- `sources.md` - every figure traced to its source and basis.
- `stats.json` - all computed figures the brief prints.
- `verification.md` - audit, independent-verification, adversarial-review, and story-gate record.
- `reviewer-notes.md` - thesis, series decisions, exception flags, challenge list, and surprises.
- `social-drafts.md` - held social copy.
- `hero-headline.txt`, `hero.png`, `hero_source/` - the headline and hero image.
- `charts/` - the three charts.
- `data/` - the raw pulls (ZORI ZIP CSV, CPI-U CSV, ZCTA GeoJSON and housing units, commercial coverage pull, warehouse extracts and ZIP assignments), the pull log with hashes and provenance, and the audit output.
- `code/` - `pull_data.py` (ZORI, CPI and ZCTA downloads), `extract_warehouse.py` (warehouse layer extracts and parcel centroids), `assign_zip_spatial.py` (geographic ZIP assignment and route agreement), `coverage_check.py` (commercial permit coverage), `audit.py` (pre-flight audit), `build_stats.py` (all printed figures), `verify_independent.py` (stdlib-only re-derivation), `make_charts.py`, `hero_composite.py`, `deposit_layer.py` (deposits the joined table into the locality stack warehouse).

## Dependencies
- `pull_data.py`: requests.
- `extract_warehouse.py`: pandas, pyarrow (reads the locality stack parquet layers).
- `assign_zip_spatial.py`: pandas, matplotlib.
- `coverage_check.py`: requests, matplotlib.
- `audit.py`: pandas.
- `build_stats.py`: pandas, numpy, scipy, matplotlib.
- `verify_independent.py`: Python standard library only.
- `make_charts.py`: matplotlib, pandas.
- `hero_composite.py`: Pillow.
- `deposit_layer.py`: pandas, pyarrow.

Reproduce: `python3 code/pull_data.py && ~/workspace/tools/venv-data/bin/python code/extract_warehouse.py && python3 code/assign_zip_spatial.py && python3 code/coverage_check.py && python3 code/audit.py && python3 code/build_stats.py && python3 code/verify_independent.py && python3 code/make_charts.py && ~/workspace/tools/venv-data/bin/python code/deposit_layer.py`

## License
CC BY 4.0. Suggested citation: Machine Readable, "Denver rents by ZIP code" (2026-12-02), https://github.com/adowlen/denver-rents-by-neighborhood-data-brief

Part of the Machine Readable locality data brief series: https://adowlen.github.io/machine-readable/
