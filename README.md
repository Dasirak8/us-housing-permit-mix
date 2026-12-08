# U.S. Housing Permit Mix

**U.S. housing authorizations fell 3.1% in 2025 even as authorizations in buildings with five or more units rose.** This case study uses Python and SQLite to show which structure types and states drove the net change in the final annual estimates.[7]

![Housing permit dashboard: national trend, changes by structure type, and largest state declines and increases](reports/dashboard.svg)

## Findings

| Measure | 2024 | 2025 | Change |
| --- | ---: | ---: | ---: |
| All authorized housing units | 1,478,000 | 1,431,616 | **−46,384 (−3.1%)** |
| Units in 1-unit structures | 981,911 | 911,903 | −70,008 |
| Units in 2-unit structures | 34,568 | 36,748 | +2,180 |
| Units in 3–4-unit structures | 19,900 | 18,993 | −907 |
| Units in 5+ unit structures | 441,621 | 463,972 | +22,351 |

- **The national decline was concentrated in 1-unit structures.** Units in 5+ unit buildings partly offset that loss. Their share of all authorized units rose from 29.9% to 32.4% (+2.5 percentage points).[7]
- **Florida and Texas illustrate why the mix matters.** Florida had the largest net increase (+4,971): it gained 16,059 units in 5+ unit buildings while losing 12,186 in 1-unit structures. Texas had the largest net decrease (−15,539), including −17,542 units in 1-unit structures.[7]

**Decision use:** For a building-materials distributor, use the state-by-structure breakdown to decide which markets to investigate first. For example, review Florida’s multifamily pipeline and Texas’s single-unit pipeline separately. Cross-check starts and local project data before changing inventory; permits alone do not tell you when projects will break ground or what they will buy.

## Data and method

The input is the U.S. Census Bureau’s Building Permits Survey, final annual State ASCII files, 2021–2025. The 2025 final estimates were released May 14, 2026.[1][2][7]

- **Grain:** One calendar-year row per state, DC or published U.S. total. The four cells count housing units by number of units in the building; they are not counts of permit documents or buildings. Use the estimated unit columns, not the reported-only block.[2][4]
- **Coverage:** There are 51 domestic geographies and one published U.S. row per year. Regions, divisions and territories are excluded. The 2021 file has two legacy-coded territory rows that are excluded by code, label and region/division. Each annual U.S. structure total equals the sum of the 50 states plus DC.[7]
- **Calculations:** SQL joins each geography to the prior calendar year. Unit change = current units − prior units. Year-over-year percent = unit change ÷ prior units. The 5+ share divides units in 5+ structures by total authorized units. State ranks use absolute count changes with direction, not growth rates; the U.S. row is never included in ranking or in the state sum. The two decompositions both reconcile to −46,384, with zero residual.[7]
- **Limits:** This is descriptive, not causal. Estimates include imputation, and Census switched to an annually updated universe in 2023; the 2021–2025 chart is historical context, not a fixed set of permit offices. Authorizations are for new privately owned residential construction and are not starts or completions.[4]

The [locked aggregate snapshot](data/state_annual_units.csv) contains 260 rows. The [source lock](data/source-lock.json) records the five publisher URLs, byte counts and SHA-256 hashes plus the snapshot digest. Source data are attributed to the U.S. Census Bureau; the interpretation is independent.[9]

## Reproduce

Requires Python 3.12+; no third-party packages or credentials. From the repository root:

```sh
python -m unittest discover -s tests -v
python build.py
```

To reacquire and verify the five source files in an empty cache and compare against the offline build:

```sh
python build.py --source-cache .cache/raw --out .cache/rebuilt
python -c "from pathlib import Path; p=Path('reports'); assert all(f.read_bytes() == (Path('.cache/rebuilt') / f.name).read_bytes() for f in p.iterdir() if f.is_file())"
```

The online path fails on an upstream byte change rather than silently rewriting the snapshot. The offline path remains available if an old publisher file changes or disappears.

- [`analysis.sql`](analysis.sql): SQLite schema, national metrics and calendar-year joins
- [`reports/state_changes.csv`](reports/state_changes.csv): 51 ranked geographies; includes structure-level changes
- [`reports/metrics.json`](reports/metrics.json): national trend, KPIs, structure changes and reconciliation
- [`reports/dashboard.svg`](reports/dashboard.svg): dashboard preview

## Sources

[1] https://www.census.gov/construction/bps/annual.html — U.S. Census Bureau — Annual Building Permits Survey release
[2] https://www.census.gov/construction/bps/sample/stateasc.pdf — U.S. Census Bureau — State ASCII file layout
[4] https://www.census.gov/construction/bps/methodology.html — U.S. Census Bureau — Building Permits Survey methodology
[7] https://www2.census.gov/econ/bps/State — U.S. Census Bureau — state ASCII data archive
[9] https://www.census.gov/about/policies/citation.html — U.S. Census Bureau — Census public-use and citation guidance
