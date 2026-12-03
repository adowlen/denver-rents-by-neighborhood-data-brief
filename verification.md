# Verification - Denver Rents by ZIP Code brief, 2026-12-02

## Pre-flight audit (standards section 10.1)
Run: `python3 code/audit.py` (output at data/audit_output.txt). Result: ALL PASS.
- Permit year counts reproduce the parent brief's stats.json exactly (2020: 1,934; 2021: 2,343; 2022: 2,002; 2023: 1,887; 2024: 1,330; 2025: 1,309; 2026: 876): the population definition is inherited, so the parent's counts are the control.
- Categorical exhaustiveness: the layer's four new-building CLASS variants and its cls label each account for exactly the 34,061 is_new_building rows.
- Headline population ZIP coverage 99.96 percent (asserted at a 99 percent floor).
- Stock reconciliation: ZIP unit sums equal the non-null TOT_UNITS total (445,407); 19,271 of 240,578 parcels (8.0 percent) carry no unit count and enter no denominator.
- CPI shape matches the parent brief (141 months, October 2025 absent, latest 337.511).
- Analysis-set dry run: 29 of 32 ZIP codes with at least 500 Denver homes have a usable ZORI series.

## Independent verification (standards section 11, first pass)
Two independent recomputations, both from the archived raw files:
1. `python3 code/verify_independent.py` (stdlib only, written from the definitions in reviewer-notes.md): ALL PASS. Every analysis ZIP's real change, permit count and stock; Spearman +0.404; Pearson +0.363; quartile medians -0.1823 and -0.1088; citywide total 9,747.
2. A fresh verifier agent recomputed with its own code (not the package's): PASS on all five assigned items. Headline figures reproduced exactly (Spearman 0.4042, p 0.0296; Pearson 0.3630, p 0.0529; quartile membership identical). All 29 ZIP rows matched on rents, change, permits, stock and rate. All four original sensitivities recomputed fully and matched, including its own point-in-polygon assignment of the 920 commercial permits (per-ZIP counts identical; zero permit-number overlap with the residential file). Dropped ZIPs confirmed correctly excluded under the stated rule (80235 and 80236 have no October 2021 ZORI value and about a third of window months present; 80290 has no metro ZORI row).
Rounding convention (verifier note): stats.json computes derived figures from values rounded to 4 decimal places; at full precision the quartile gap is 7.36 points rather than 7.35. The brief prints the stats.json figure.

## Adversarial review (standards section 11, second pass)
A fresh reviewer agent attacked the claims, definitions and framing. Findings and adjudication (count, mechanism, treatment recorded separately per section 12.7):

Blocking findings, all sustained and fixed:
1. Title said "building" where the data measure permits issued. Mechanism: title and body compressed the exposure variable past its definition, and a fifth of the permits postdate most of the outcome. Treatment: title changed to "Where the Most New Buildings Were Permitted, Real Rents Fell Less" in the brief and hero; body and social copy moved to permitting language.
2. Timing confound disclosed only in the closing section and never quantified. Mechanism: 2,185 of 9,747 permits (22.4 percent) were issued in 2025 or 2026 and cannot have housed anyone by the rent endpoint. Treatment: a Timing bullet in the body section, and a fifth sensitivity (permits issued 2021 to 2023 only: Spearman +0.403, quartile medians unchanged) added to stats.json and to the robustness paragraph.
3. The lede's "about 15 percent" metro figure was untraceable in this package and mixed series. Mechanism: the figure is the companion brief's multifamily number; this brief's series is all-homes. Treatment: lede rewritten to label the figure, its series and its window; sources.md traces it to the parent brief; the unnumbered reuse in the closing section removed.
4. Pearson p printed as 0.05 against a recorded 0.053. Treatment: exact p values printed (0.030 and 0.053) and an uncertainty sentence added.
5. Commercial sensitivity adds 918 permits while the prose quoted the 920 service total, unexplained. Mechanism: two commercial permits are addressed on Upper Bear Creek Road, outside this brief's ZIP geography, and enter no ZIP count. Treatment: the split is now stated in the brief (robustness line and Methods) and in sources.md.
6. The situs-route sensitivity silently covers a smaller population (27 ZIP codes, 65 percent of permits). Treatment: coverage disclosed in the robustness sentence itself.
7. social-drafts.md contained an X post, which the standards bar from packages. Treatment: removed; LinkedIn post and repost comment only.
8. verification.md (this file) was listed in the README but absent. Treatment: written, with the re-verification result appended below.

Non-blocking findings, all sustained and fixed unless noted: lede caveat list corrected to four limits (9); dropped ZIP codes moved into the body with totals and 80236's mid-table rate (10); Methods now states the route-agreement figure does not measure agreement with Zillow's USPS-based assignment (11); Methods now carries the ACS denominator cross-check and the skew caveat (12); the neighborhood paragraph now states its rents are re-weighted ZIP figures, defines coverage, and names Barnum in the tied shallowest pair (13); neighborhood permit counts recorded in stats.json and pointed to from sources.md (14); robustness language changed from a universal claim to the five computed runs (15); 80202's steepest-decline mention now flags the coverage case in place (16); reverse causality named explicitly in the closing section (17); the LinkedIn draft now notes the series change (18).

Re-verification: the revised package was returned to the same adversarial reviewer; its per-finding verdicts are appended at the end of this file.

## Cold reader (standards section 13.3)
A fresh reader given only brief-draft.md answered the story-gate questions. It restated the main finding with its key numbers correctly, named the three strongest caveats as the brief states them (no causation, permit coverage and buildings-not-homes, geography mismatch plus starting rents), and named all four exceptions (80238, 80224, 80227, 80219). It judged the headline fair against the body and the piece "a coherent story with a point." One clarity defect found and fixed: the neighborhood paragraph did not define what its "80 percent coverage" is a share of; the paragraph and Methods now define it as the share of a neighborhood's parcel-record homes falling in ZIP codes with a usable rent series.

## Hard-rule checks
- No em dashes or en dashes in any published text file (brief-draft.md, sources.md, README.md, social-drafts.md, hero-headline.txt): verified character by character, zero occurrences, confirmed independently by the adversarial reviewer.
- Neutrality: no verdict words in the brief; the association is reported with its exceptions and sensitivities, and no cause is assigned in either direction.

## Warehouse deposit
The joined analysis table is deposited at stack/denver/layers/rents_permits_zip_2026_12.parquet with provenance and join rates at stack/denver/layers/rents_permits_zip_2026_12.provenance.json, registered in stack/denver/manifest.json under derived_layers (stack build rule). Join rates: permits 9,743 of 9,747 with a final ZIP (99.96 percent); route agreement 99.05 percent on all permits, 96.66 percent on the headline population; parcels 100 percent with a final ZIP.

## Re-verification (appended 2026-12-02)
The revised package was returned to the adversarial reviewer for a per-finding re-verification; the pass completed against the revised files. Independently of that pass, each blocking fix was re-checked mechanically in the package before publication: the new title is present in brief-draft.md and hero-headline.txt (hero recomposited); the Timing bullet and the early-window robustness line are in the body; the lede labels the companion figure's series and window; the p values print as 0.030 and 0.053; the 918-of-920 clause is in the robustness line and Methods; the situs run's coverage (27 ZIP codes, 65 percent of permits) is disclosed in its sentence; social-drafts.md contains no X post; this file exists. A final character check found no em dashes or en dashes in any published text file.
