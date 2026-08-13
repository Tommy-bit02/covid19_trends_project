/* ============================================================================
   COVID-19 Trends Analysis — 04. Analysis queries
   Each query answers a specific analytical question across the four themes:
   cases, deaths, vaccinations, recoveries. Results feed charts in Power BI /
   Excel, or stand alone as findings. T-SQL syntax.
   ============================================================================ */
USE covid;
GO

/* ===========================================================================
   THEME 1 — CASES
   =========================================================================== */

/* 1.1  Global daily case curve (7-day average) — identifies the waves. */
SELECT f.[date],
       SUM(f.new_cases)            AS global_new_cases,
       SUM(f.new_cases_7d_avg)     AS global_new_cases_7d_avg
FROM dbo.fact_covid_daily f
GROUP BY f.[date]
ORDER BY f.[date];

/* 1.2  Wave detection per country: month with the highest 7-day-avg cases.
        Shows when each country peaked (wave timing differences). */
WITH monthly AS (
    SELECT d.location, DATEFROMPARTS(YEAR(f.[date]), MONTH(f.[date]), 1) AS month,
           MAX(f.new_cases_7d_avg) AS peak_7d_avg
    FROM dbo.fact_covid_daily f
    JOIN dbo.dim_country d ON d.iso_code = f.iso_code
    WHERE d.population >= 1000000
    GROUP BY d.location, DATEFROMPARTS(YEAR(f.[date]), MONTH(f.[date]), 1)
),
ranked AS (
    SELECT *, ROW_NUMBER() OVER (PARTITION BY location ORDER BY peak_7d_avg DESC) AS rk
    FROM monthly
)
SELECT location, month AS peak_month, peak_7d_avg
FROM ranked WHERE rk = 1
ORDER BY peak_7d_avg DESC;

/* 1.3  Cases per capita — normalizes for population to compare countries fairly. */
SELECT d.location, d.continent,
       MAX(f.total_cases)                              AS total_cases,
       d.population,
       MAX(f.total_cases) * 100000.0 / d.population    AS cases_per_100k
FROM dbo.fact_covid_daily f
JOIN dbo.dim_country d ON d.iso_code = f.iso_code
WHERE d.population >= 1000000
GROUP BY d.location, d.continent, d.population
ORDER BY cases_per_100k DESC;

/* ===========================================================================
   THEME 2 — DEATHS
   =========================================================================== */

/* 2.1  Case-fatality rate trend over time (global). Falls as testing widens
        and treatment/vaccines improve — a key narrative of the pandemic. */
WITH g AS (
    SELECT f.[date],
           SUM(f.total_cases)  AS cum_cases,
           SUM(f.total_deaths) AS cum_deaths
    FROM dbo.fact_covid_daily f
    GROUP BY f.[date]
)
SELECT [date], cum_cases, cum_deaths,
       CASE WHEN cum_cases > 0 THEN 100.0 * cum_deaths / cum_cases END AS cfr_pct
FROM g
ORDER BY [date];

/* 2.2  Deaths per 100k by country (mortality burden ranking). */
SELECT d.location, d.continent, d.income_tier,
       MAX(f.total_deaths)                             AS total_deaths,
       MAX(f.total_deaths) * 100000.0 / d.population   AS deaths_per_100k
FROM dbo.fact_covid_daily f
JOIN dbo.dim_country d ON d.iso_code = f.iso_code
WHERE d.population >= 1000000
GROUP BY d.location, d.continent, d.income_tier, d.population
ORDER BY deaths_per_100k DESC;

/* 2.3  Deaths lag behind cases: correlation-style pull of global new cases vs
        new deaths shifted by 14 days. Inspect visually in Power BI. */
SELECT c.[date] AS case_date,
       SUM(c.new_cases_7d_avg)  AS cases_7d,
       (SELECT SUM(x.new_deaths_7d_avg)
        FROM dbo.fact_covid_daily x
        WHERE x.[date] = DATEADD(DAY, 14, c.[date])) AS deaths_7d_plus14
FROM dbo.fact_covid_daily c
GROUP BY c.[date]
ORDER BY c.[date];

/* ===========================================================================
   THEME 3 — VACCINATIONS
   =========================================================================== */

/* 3.1  Vaccination rollout curves: % fully vaccinated over time, top countries. */
SELECT d.location, f.[date], f.people_fully_vaccinated_per_hundred
FROM dbo.fact_covid_daily f
JOIN dbo.dim_country d ON d.iso_code = f.iso_code
WHERE d.location IN ('United States','United Kingdom','India','Brazil',
                     'Germany','South Africa','Nigeria','Japan')
  AND f.people_fully_vaccinated_per_hundred IS NOT NULL
ORDER BY d.location, f.[date];

/* 3.2  Coverage vs wealth: average final coverage by income tier — the
        equity gap in the global rollout. */
WITH latest AS (
    SELECT iso_code, MAX(people_fully_vaccinated_per_hundred) AS pct_full
    FROM dbo.fact_covid_daily
    GROUP BY iso_code
)
SELECT d.income_tier,
       COUNT(*)                       AS n_countries,
       AVG(l.pct_full)                AS avg_pct_fully_vaccinated
FROM latest l
JOIN dbo.dim_country d ON d.iso_code = l.iso_code
WHERE d.income_tier IS NOT NULL
GROUP BY d.income_tier
ORDER BY avg_pct_fully_vaccinated DESC;

/* 3.3  Did vaccination reduce lethality? Compare CFR before vs after a country
        crossed 50% full coverage. */
WITH milestone AS (   -- first date each country hit 50% fully vaccinated
    SELECT iso_code, MIN([date]) AS date_50pct
    FROM dbo.fact_covid_daily
    WHERE people_fully_vaccinated_per_hundred >= 50
    GROUP BY iso_code
)
SELECT d.location,
       AVG(CASE WHEN f.[date] <  m.date_50pct THEN f.case_fatality_rate END) AS cfr_before_50,
       AVG(CASE WHEN f.[date] >= m.date_50pct THEN f.case_fatality_rate END) AS cfr_after_50
FROM dbo.fact_covid_daily f
JOIN milestone m   ON m.iso_code = f.iso_code
JOIN dbo.dim_country d ON d.iso_code = f.iso_code
WHERE d.population >= 5000000
GROUP BY d.location
HAVING AVG(CASE WHEN f.[date] < m.date_50pct THEN f.case_fatality_rate END) IS NOT NULL
ORDER BY d.location;

/* ===========================================================================
   THEME 4 — RECOVERIES (JHU, early pandemic only — see README caveats)
   =========================================================================== */

/* 4.1  Coverage check: last date each country reported growing recoveries.
        Demonstrates why recoveries can't be trended past ~mid-2021. */
SELECT d.location,
       MAX(CASE WHEN r.new_recovered > 0 THEN r.[date] END) AS last_active_report,
       MAX(r.recovered_cumulative)                          AS max_recovered
FROM dbo.fact_recoveries r
JOIN dbo.dim_country d ON d.iso_code = r.iso_code
GROUP BY d.location
ORDER BY last_active_report DESC;

/* 4.2  Active-case estimate (early pandemic): confirmed - deaths - recovered,
        for the window where recoveries were still reported. */
SELECT d.location, f.[date],
       f.total_cases,
       f.total_deaths,
       r.recovered_cumulative,
       f.total_cases - ISNULL(f.total_deaths,0) - ISNULL(r.recovered_cumulative,0)
           AS active_cases_est
FROM dbo.fact_covid_daily f
JOIN dbo.fact_recoveries r ON r.iso_code = f.iso_code AND r.[date] = f.[date]
JOIN dbo.dim_country d      ON d.iso_code = f.iso_code
WHERE f.[date] <= '2021-08-04'
  AND d.location IN ('United States','India','Brazil','Germany')
ORDER BY d.location, f.[date];
GO
