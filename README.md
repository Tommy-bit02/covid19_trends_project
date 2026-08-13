# COVID-19 Trends Analysis

An end-to-end data analysis of global COVID-19 trends across four themes — **cases, deaths, vaccinations, and recoveries** — built with a SQL transformation layer, an Excel analysis workbook, and a Power BI dashboard.

---

## 1. Objective

Quantify how the pandemic evolved worldwide and answer:

- **Cases** — When did waves occur, and how did their timing and size differ across countries?
- **Deaths** — How did the case-fatality rate change over time, and which countries bore the heaviest per-capita mortality?
- **Vaccinations** — How fast did coverage grow, how unequal was the rollout, and did higher coverage coincide with lower lethality?
- **Recoveries** — What can (and cannot) be said about recoveries given the data that exists?

## Visualizations

A full chart suite lives in [`charts/`](charts/), and an **interactive dashboard** (hover, zoom, toggle series) is in [`docs/dashboard.html`](docs/dashboard.html) — open it locally or host it free with GitHub Pages (see below).

**Global daily new cases (7-day average)** — the pandemic's waves, peaking in Dec 2022.

![Global cases](charts/01_global_cases.png)

**Global case-fatality rate over time** — very high early (limited testing), then falling as testing widened and vaccines arrived.

![Case-fatality rate](charts/03_case_fatality_rate.png)

**Cases vs deaths** — deaths trail each wave of cases.

![Cases vs deaths](charts/07_cases_vs_deaths.png)

**Deaths per 100,000 — top 15 countries** — per-capita mortality, led by Peru.

![Deaths per 100k](charts/04_deaths_per_100k.png)

**Vaccination rollout** — how fast each country reached full coverage.

![Vaccination rollout](charts/05_vaccination_rollout.png)

**The vaccination equity gap** — a ~40-point spread between the richest and poorest country groups.

![Vaccination equity](charts/06_vaccination_equity.png)

**Why recoveries can't be trended** — reported recoveries collapse around mid-2021 (the core data caveat, visualized).

![Recoveries gap](charts/08_recoveries_gap.png)

Two more charts (global deaths, deaths by continent) are in [`charts/`](charts/). All are generated from the cleaned data by `build_charts.py`.

### Host the interactive dashboard on GitHub Pages

1. Push the repo (already done).
2. On GitHub: **Settings → Pages → Source: Deploy from a branch → main → /docs → Save**.
3. After a minute, your dashboard is live at `https://<your-username>.github.io/<repo>/dashboard.html`.

## Getting started

```bash
# 1. (optional) regenerate the cleaned data from source
pip install -r requirements.txt
python3 etl_build.py            # downloads OWID + JHU, writes data/clean/*.csv

# 2. run the SQL layer (SQL Server / Azure SQL) in order
#    01_create_schema.sql → 02_load_staging.sql → 03_clean_transform.sql → 04_analysis_queries.sql

# 3. open the analysis workbook
#    output/covid_analysis.xlsx

# 4. build the dashboard following docs/powerbi_build_guide.md
```

### Push to GitHub

```bash
cd covid19_trends_project
git init
git add .
git commit -m "COVID-19 trends analysis: SQL pipeline, Excel workbook, Power BI guide"
git branch -M main
git remote add origin https://github.com/<your-username>/<your-repo>.git
git push -u origin main
```

> Heads-up: `data/clean/fact_covid_daily.csv` is ~59 MB. GitHub accepts files up to 100 MB but shows a warning above 50 MB. If you'd rather keep the repo lean, uncomment that path in `.gitignore` and note that `etl_build.py` regenerates it. For files over 100 MB you'd need [Git LFS](https://git-lfs.com).

## 2. Data sources

| Source | Provides | Coverage | Status when retrieved (Aug 2026) |
|---|---|---|---|
| **Our World in Data (OWID)** — COVID-19 dataset | Cases, deaths, vaccinations, hospitalisations, excess mortality, country attributes | Jan 2020 – 2024 | GitHub repo archived 24 Mar 2026; data still downloadable. Cases/deaths sourced upstream from the **WHO COVID-19 Dashboard**. |
| **Johns Hopkins CSSE** — `time_series_covid19_recovered_global` | Recovered cases only | 22 Jan 2020 – 10 Mar 2023 | Collection ended 10 Mar 2023; raw repo remains archived and downloadable. |

**Citations**

- Our World in Data (2026). *Data on COVID-19 (Coronavirus)*. Processed by OWID from the WHO COVID-19 Dashboard. https://github.com/owid/covid-19-data — download: https://docs.owid.io/projects/etl/api/covid/
- World Health Organization. *WHO COVID-19 Dashboard — daily cases and deaths.* https://data.who.int/dashboards/covid19
- Johns Hopkins University Center for Systems Science and Engineering (CSSE). *COVID-19 Data Repository.* https://github.com/CSSEGISandData/COVID-19

## 3. The recoveries caveat (read before using that theme)

Recoveries are the **weakest metric in the entire project**, by a wide margin. Johns Hopkins was one of the only institutions ever to track recovered cases, and even it limited them to country-level estimates early on because reporting methods were inconsistent. In this dataset the reporting effectively stops in **mid-2021**:

| Country | Last date with new recoveries reported |
|---|---|
| United States | Dec 2020 |
| Brazil | Jul 2021 |
| Germany / France / India | Aug 2021 |

**Consequence:** recoveries are treated as an **early-pandemic metric only**. They are stored in a *separate* fact table (`fact_recoveries`) and never blended into the main analysis without this caveat. Where a "burden" measure is needed after 2021, use **active hospitalisations**, **ICU patients**, or **excess mortality** instead — all of which have far better coverage.

## 4. Methodology

A five-stage pipeline. Each stage maps to a tool in the stack.

1. **Acquisition** — Download the OWID compact dataset and the JHU recovered time series from their archived repositories; record the retrieval date so the snapshot is reproducible (these datasets get revised retroactively).
2. **Staging & cleaning (SQL)** — Land raw rows in `stg.*` tables, then apply cleaning rules moving to the clean fact tables:
   - **R1** Keep country-level rows only (drop OWID aggregates — *World*, continents, income groups).
   - **R2** Clamp negative daily counts to 0 (they are reporting corrections, not real negatives).
   - **R3** Recompute **7-day rolling averages** with window functions (raw daily numbers are dominated by weekday reporting noise).
   - **R4** Derive **case-fatality rate** = `total_deaths / total_cases`, guarded against divide-by-zero.
   - **R5** De-duplicate on `(iso_code, date)`.
3. **Transformation (SQL)** — Build a star schema: one **fact** table at country-day grain plus a **dim_country** dimension (region, population, GDP-per-capita income tier). Derive per-capita rates and coverage percentages.
4. **Validation (Excel)** — Pivot the cleaned output and check global totals against published figures **before** trusting the dashboard.
5. **Visualisation (Power BI + Excel)** — Model the star schema, write DAX measures, build the report pages. See `docs/powerbi_build_guide.md`.

### Validation result

Summing each country's latest cumulative figures gives **≈ 770.7 million cases** and **≈ 7.0 million deaths**, consistent with published WHO global totals — confirming the cleaning did not drop or double-count material volume.

### A note on tooling

The repository ships a Python ETL (`etl_build.py`) that produces the clean CSVs, so the deliverables are reproducible without a running SQL Server. The `sql/` scripts express the **same** cleaning and transformation logic in T-SQL — they are the canonical transformation layer to run in SQL Server / Azure SQL (PostgreSQL variants noted inline). Either path yields identical clean tables.

## 5. Repository layout

```
covid19_trends_project/
├── README.md                     ← this file (methodology + sources)
├── LICENSE                       ← MIT (code); data licensing noted inside
├── requirements.txt              ← Python deps for the ETL
├── .gitignore                    ← excludes raw source + cruft
├── etl_build.py                  ← Python ETL (raw → clean CSVs)
├── build_charts.py               ← generates the PNG chart suite
├── build_dashboard.py            ← generates the interactive dashboard
├── charts/                       ← PNG charts (embedded in this README)
├── sql/
│   ├── 01_create_schema.sql      ← staging, dim, fact tables
│   ├── 02_load_staging.sql       ← BULK INSERT / \copy loaders
│   ├── 03_clean_transform.sql    ← cleaning rules R1–R5 in SQL
│   └── 04_analysis_queries.sql   ← 12 analysis queries across the 4 themes
├── data/clean/                   ← cleaned outputs
│   ├── dim_country.csv
│   ├── fact_covid_daily.csv      ← main fact (Power BI source)
│   ├── fact_recoveries.csv       ← JHU recoveries (separate, caveated)
│   └── agg_*.csv                 ← pre-aggregated tables for Excel
├── output/
│   └── covid_analysis.xlsx       ← Excel analysis workbook (5 sheets, live formulas + charts)
└── docs/
    ├── powerbi_build_guide.md    ← data model, DAX measures, page-by-page build
    └── dashboard.html            ← interactive Plotly dashboard (GitHub Pages ready)
```

## 6. Data dictionary (fact_covid_daily)

| Column | Meaning |
|---|---|
| `iso_code`, `date` | Composite key (country × day) |
| `total_cases`, `new_cases`, `new_cases_7d_avg` | Cumulative, daily, and smoothed confirmed cases |
| `total_deaths`, `new_deaths`, `new_deaths_7d_avg` | Cumulative, daily, and smoothed deaths |
| `case_fatality_rate` | `total_deaths / total_cases` (fraction) |
| `total_cases_per_million`, `total_deaths_per_million` | Population-normalised cumulative rates |
| `people_fully_vaccinated_per_hundred` | % of population fully vaccinated |
| `new_vaccinations_smoothed` | Smoothed daily doses administered |
| `reproduction_rate`, `icu_patients`, `hosp_patients` | Transmission and hospital-burden indicators |
| `excess_mortality_cumulative` | Cumulative excess deaths vs baseline (best true-toll proxy) |

## 7. Headline findings

- **Waves:** the global 7-day-average case curve peaks in **late December 2022** (the Omicron-era surge), the single largest wave by reported cases.
- **Falling lethality:** every large country shows a sharp drop in case-fatality rate after crossing 50% full vaccination (e.g. United Kingdom ~10.9% → ~1.1%, United States ~2.7% → ~1.2%). Early-pandemic CFR is inflated by limited testing, so read the *trend*, not the absolute early values.
- **Mortality burden:** **Peru** has the highest deaths-per-100k of any country over 1M population, followed by several Eastern-European countries.
- **Vaccination equity gap:** final coverage averages **76.5%** in high-income countries versus **36.9%** in low-income countries — a ~40-point gap.

## 8. Limitations

- Confirmed cases undercount true infections (limited/at-home testing, especially from 2022). **Excess mortality** is the more reliable true-toll proxy.
- Cross-country comparisons are affected by differing test capacity, reporting cadence, and death-attribution rules.
- Recoveries: see §3. Not analysable past mid-2021.
