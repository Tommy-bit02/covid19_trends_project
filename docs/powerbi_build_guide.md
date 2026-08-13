# Power BI Build Guide

How to turn the cleaned tables into a four-page COVID-19 dashboard. Assumes Power BI Desktop.

---

## 1. Load the data

**Get Data → Text/CSV** for each of these (or **Get Data → SQL Server** and point at the `covid` database if you ran the SQL layer):

- `data/clean/fact_covid_daily.csv` → rename table **Fact**
- `data/clean/dim_country.csv` → rename table **Country**
- `data/clean/fact_recoveries.csv` → rename table **Recoveries**

In **Power Query**, set data types explicitly (dates as *Date*, all metrics as *Decimal/Whole Number*) before **Close & Apply** — auto-detection sometimes reads sparse numeric columns as text.

## 2. Create a Date table

You need a dedicated date dimension for time intelligence. **Modeling → New Table**:

```DAX
Calendar =
ADDCOLUMNS(
    CALENDAR (DATE(2020,1,1), DATE(2024,12,31)),
    "Year",        YEAR([Date]),
    "Month No",    MONTH([Date]),
    "Month",       FORMAT([Date], "MMM YYYY"),
    "Quarter",     "Q" & FORMAT([Date], "Q YYYY"),
    "Year-Month",  FORMAT([Date], "YYYY-MM")
)
```

Then **Table tools → Mark as Date Table** → choose `[Date]`.

## 3. Model relationships

Build a simple star schema (all one-to-many, single direction):

```
Country[iso_code]  1 ──── *  Fact[iso_code]
Calendar[Date]     1 ──── *  Fact[date]
Country[iso_code]  1 ──── *  Recoveries[iso_code]
Calendar[Date]     1 ──── *  Recoveries[date]
```

Keep **Recoveries** loosely coupled — it only overlaps the 2020–2021 window. Do not force its relationships to filter the main pages.

## 4. Core DAX measures

Create a dedicated **_Measures** table (Enter Data → blank table) and add:

```DAX
-- CASES
New Cases = SUM ( Fact[new_cases] )
New Cases 7d = AVERAGE ( Fact[new_cases_7d_avg] )
Total Cases = SUM ( Fact[total_cases] )

-- DEATHS
New Deaths = SUM ( Fact[new_deaths] )
Total Deaths = SUM ( Fact[total_deaths] )
Case Fatality % =
DIVIDE ( [Total Deaths], [Total Cases] )      -- format as %

-- PER-CAPITA (needs population from Country)
Population = SUM ( Country[population] )
Cases per 100k  = DIVIDE ( [Total Cases],  [Population] ) * 100000
Deaths per 100k = DIVIDE ( [Total Deaths], [Population] ) * 100000

-- VACCINATIONS
% Fully Vaccinated = MAX ( Fact[people_fully_vaccinated_per_hundred] )
Daily Doses = SUM ( Fact[new_vaccinations_smoothed] )

-- TIME INTELLIGENCE
New Cases MoM % =
VAR curr = [New Cases]
VAR prev = CALCULATE ( [New Cases], DATEADD ( Calendar[Date], -1, MONTH ) )
RETURN DIVIDE ( curr - prev, prev )

Cumulative Deaths =
CALCULATE ( [Total Deaths],
    FILTER ( ALL ( Calendar[Date] ), Calendar[Date] <= MAX ( Calendar[Date] ) ) )
```

> Note on `Total Cases`/`Total Deaths`: because the source columns are already **cumulative**, use `MAX` per country when a single latest value is wanted, and `SUM` only when aggregating the latest values across countries in a summary visual. For the KPI cards on the overview page, prefer:
> ```DAX
> Latest Total Cases =
> SUMX ( VALUES ( Country[iso_code] ),
>        CALCULATE ( MAX ( Fact[total_cases] ) ) )
> ```

## 5. Pages

### Page 1 — Overview
- **KPI cards:** `Latest Total Cases`, `Latest Total Deaths` (a `Latest Total Deaths` built like the measure above), `Case Fatality %`, `% Fully Vaccinated` (global).
- **Line chart:** `New Cases 7d` and `New Deaths 7d` by `Calendar[Date]` — the wave chart. Add a secondary axis for deaths.
- **Slicers:** `Country[continent]`, `Calendar[Year]`.

### Page 2 — Cases & Deaths
- **Map (filled):** `Deaths per 100k` by `Country[location]`.
- **Bar chart:** top 15 countries by `Cases per 100k`.
- **Line chart:** `Case Fatality %` over time (watch it fall as testing widens and vaccines arrive).
- **Decomposition tree** (optional): `Total Deaths` broken down by continent → income tier → country.

### Page 3 — Vaccinations
- **Line chart:** `% Fully Vaccinated` over time, legend = `Country[location]` (pick 6–8 countries via slicer).
- **Clustered column:** average `% Fully Vaccinated` by `Country[income_tier]` — the equity gap (High ≈ 76%, Low ≈ 37%).
- **Scatter:** `% Fully Vaccinated` (x) vs `Case Fatality %` (y), one dot per country, size = population.

### Page 4 — Recoveries (early pandemic)
- **Text box up top** stating the caveat: recoveries reliable only through mid-2021.
- **Line chart** from the **Recoveries** table: `SUM(Recoveries[recovered_cumulative])` by date, filtered to `Date ≤ 2021-08-04`.
- **Active cases estimate** (card/line): `Total Cases − Total Deaths − Recovered`, same date filter.

## 6. Formatting tips

- Theme: one accent colour for cases, a contrasting one for deaths; keep it consistent across pages.
- Turn on **data labels** only on KPI cards and the equity column chart — not on dense time series.
- Add a **date-range slicer** synced across all pages (View → Sync slicers).
- Publish to the Power BI Service and set a scheduled refresh only if you point at a live SQL source; the CSV snapshot is static by design.
