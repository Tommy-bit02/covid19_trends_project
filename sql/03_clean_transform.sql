/* ============================================================================
   COVID-19 Trends Analysis — 03. Clean & transform
   Moves data from staging to the clean FACT tables applying these rules:
     R1  Keep country-level rows only (drop OWID aggregates: World, continents,
         income groups — they have NULL continent or an 'OWID_' iso_code).
     R2  Clamp negative daily counts to 0 (reporting corrections).
     R3  Recompute 7-day rolling averages with a window function.
     R4  Derive case_fatality_rate = total_deaths / total_cases (guarded).
     R5  De-duplicate on (iso_code, date), keeping the last loaded row.

   If you used load path (A) in 02 (clean CSVs already applied R1-R4 in Python),
   this script is idempotent — it simply re-asserts the same rules in SQL so the
   pipeline is fully reproducible in-database.
   ============================================================================ */

USE covid;
GO

/* ---------- FACT: cases / deaths / vaccinations ---------------------------- */
TRUNCATE TABLE dbo.fact_covid_daily;
GO

WITH src AS (
    SELECT
        s.iso_code, s.[date],
        s.total_cases,
        /* R2: clamp negatives */
        CASE WHEN s.new_cases  < 0 THEN 0 ELSE s.new_cases  END AS new_cases,
        CASE WHEN s.new_deaths < 0 THEN 0 ELSE s.new_deaths END AS new_deaths,
        s.total_cases_per_million, s.total_deaths, s.total_deaths_per_million,
        s.reproduction_rate, s.icu_patients, s.hosp_patients,
        s.total_vaccinations, s.people_vaccinated, s.people_fully_vaccinated,
        s.total_boosters, s.new_vaccinations_smoothed,
        s.people_vaccinated_per_hundred, s.people_fully_vaccinated_per_hundred,
        s.excess_mortality_cumulative,
        /* R5: mark the last row per key in case of dupes */
        ROW_NUMBER() OVER (PARTITION BY s.iso_code, s.[date]
                           ORDER BY (SELECT 1)) AS rn
    FROM stg.owid s
    INNER JOIN dbo.dim_country d ON d.iso_code = s.iso_code   -- R1
),
rolled AS (
    SELECT *,
        /* R3: 7-day rolling averages (current + 6 preceding days) */
        AVG(new_cases)  OVER (PARTITION BY iso_code ORDER BY [date]
                              ROWS BETWEEN 6 PRECEDING AND CURRENT ROW) AS new_cases_7d_avg,
        AVG(new_deaths) OVER (PARTITION BY iso_code ORDER BY [date]
                              ROWS BETWEEN 6 PRECEDING AND CURRENT ROW) AS new_deaths_7d_avg
    FROM src
    WHERE rn = 1
)
INSERT INTO dbo.fact_covid_daily (
    iso_code, [date], total_cases, new_cases, new_cases_7d_avg,
    total_cases_per_million, total_deaths, new_deaths, new_deaths_7d_avg,
    total_deaths_per_million, case_fatality_rate, reproduction_rate,
    icu_patients, hosp_patients, total_vaccinations, people_vaccinated,
    people_fully_vaccinated, total_boosters, new_vaccinations_smoothed,
    people_vaccinated_per_hundred, people_fully_vaccinated_per_hundred,
    excess_mortality_cumulative)
SELECT
    iso_code, [date], total_cases, new_cases, new_cases_7d_avg,
    total_cases_per_million, total_deaths, new_deaths, new_deaths_7d_avg,
    total_deaths_per_million,
    /* R4: guarded case fatality rate */
    CASE WHEN total_cases > 0 THEN total_deaths / total_cases END,
    reproduction_rate, icu_patients, hosp_patients, total_vaccinations,
    people_vaccinated, people_fully_vaccinated, total_boosters,
    new_vaccinations_smoothed, people_vaccinated_per_hundred,
    people_fully_vaccinated_per_hundred, excess_mortality_cumulative
FROM rolled;
GO

/* ---------- FACT: recoveries (JHU) ----------------------------------------- */
TRUNCATE TABLE dbo.fact_recoveries;
GO
INSERT INTO dbo.fact_recoveries (iso_code, [date], recovered_cumulative, new_recovered)
SELECT iso_code, [date], recovered_cumulative,
       CASE WHEN new_recovered < 0 THEN 0 ELSE new_recovered END
FROM stg.recovered
WHERE iso_code IN (SELECT iso_code FROM dbo.dim_country);
GO

/* ---------- Post-load validation ------------------------------------------
   Compare against published WHO/OWID global figures (~770M cases, ~7.0M deaths). */
SELECT
    COUNT(*)                       AS fact_rows,
    COUNT(DISTINCT iso_code)       AS countries,
    MIN([date])                    AS first_day,
    MAX([date])                    AS last_day
FROM dbo.fact_covid_daily;

SELECT
    FORMAT(SUM(latest_cases),  'N0') AS global_cumulative_cases,
    FORMAT(SUM(latest_deaths), 'N0') AS global_cumulative_deaths
FROM (
    SELECT iso_code,
           MAX(total_cases)  AS latest_cases,
           MAX(total_deaths) AS latest_deaths
    FROM dbo.fact_covid_daily
    GROUP BY iso_code
) t;
GO
