/* ============================================================================
   COVID-19 Trends Analysis — 01. Schema
   Dialect: T-SQL (SQL Server / Azure SQL). Notes mark PostgreSQL differences.
   Run order: 01 -> 02 -> 03 -> 04
   ============================================================================ */

IF DB_ID('covid') IS NULL
    CREATE DATABASE covid;
GO
USE covid;
GO

/* ---------- STAGING ---------------------------------------------------------
   Raw landing tables. Everything loads as-is (wide types, NULLs allowed) so a
   bad row never blocks the load. Cleaning happens in 03_clean_transform.sql. */

IF OBJECT_ID('stg.owid', 'U') IS NOT NULL DROP TABLE stg.owid;
IF OBJECT_ID('stg.recovered', 'U') IS NOT NULL DROP TABLE stg.recovered;
GO
IF SCHEMA_ID('stg') IS NULL EXEC('CREATE SCHEMA stg');
GO

CREATE TABLE stg.owid (
    iso_code                              VARCHAR(10),
    location                              VARCHAR(100),
    continent                             VARCHAR(50),
    [date]                                DATE,
    total_cases                           FLOAT,
    new_cases                             FLOAT,
    new_cases_7d_avg                      FLOAT,
    total_cases_per_million               FLOAT,
    new_cases_smoothed_per_million        FLOAT,
    total_deaths                          FLOAT,
    new_deaths                            FLOAT,
    new_deaths_7d_avg                     FLOAT,
    total_deaths_per_million              FLOAT,
    new_deaths_smoothed_per_million       FLOAT,
    case_fatality_rate                    FLOAT,
    reproduction_rate                     FLOAT,
    icu_patients                          FLOAT,
    hosp_patients                         FLOAT,
    total_vaccinations                    FLOAT,
    people_vaccinated                     FLOAT,
    people_fully_vaccinated               FLOAT,
    total_boosters                        FLOAT,
    new_vaccinations_smoothed             FLOAT,
    people_vaccinated_per_hundred         FLOAT,
    people_fully_vaccinated_per_hundred   FLOAT,
    total_boosters_per_hundred            FLOAT,
    excess_mortality                      FLOAT,
    excess_mortality_cumulative           FLOAT,
    population                            FLOAT
);

CREATE TABLE stg.recovered (
    iso_code               VARCHAR(10),
    jhu_country            VARCHAR(100),
    [date]                 DATE,
    recovered_cumulative   FLOAT,
    new_recovered          FLOAT
);
GO

/* ---------- DIMENSION -------------------------------------------------------
   One row per country. Static attributes used to slice every analysis. */

IF OBJECT_ID('dbo.dim_country', 'U') IS NOT NULL DROP TABLE dbo.dim_country;
GO
CREATE TABLE dbo.dim_country (
    iso_code                   VARCHAR(10)  NOT NULL PRIMARY KEY,
    location                   VARCHAR(100) NOT NULL,
    continent                  VARCHAR(50),
    population                 BIGINT,
    population_density         FLOAT,
    median_age                 FLOAT,
    gdp_per_capita             FLOAT,
    life_expectancy            FLOAT,
    human_development_index    FLOAT,
    hospital_beds_per_thousand FLOAT,
    income_tier                VARCHAR(20)   -- Low / Lower-middle / Upper-middle / High
);
GO

/* ---------- FACT ------------------------------------------------------------
   Cleaned daily grain: one row per country per day. This is the table Power BI
   and Excel connect to. Built from staging by 03_clean_transform.sql. */

IF OBJECT_ID('dbo.fact_covid_daily', 'U') IS NOT NULL DROP TABLE dbo.fact_covid_daily;
GO
CREATE TABLE dbo.fact_covid_daily (
    iso_code                              VARCHAR(10) NOT NULL,
    [date]                                DATE        NOT NULL,
    total_cases                           FLOAT,
    new_cases                             FLOAT,
    new_cases_7d_avg                      FLOAT,
    total_cases_per_million               FLOAT,
    total_deaths                          FLOAT,
    new_deaths                            FLOAT,
    new_deaths_7d_avg                     FLOAT,
    total_deaths_per_million              FLOAT,
    case_fatality_rate                    FLOAT,
    reproduction_rate                     FLOAT,
    icu_patients                          FLOAT,
    hosp_patients                         FLOAT,
    total_vaccinations                    FLOAT,
    people_vaccinated                     FLOAT,
    people_fully_vaccinated               FLOAT,
    total_boosters                        FLOAT,
    new_vaccinations_smoothed             FLOAT,
    people_vaccinated_per_hundred         FLOAT,
    people_fully_vaccinated_per_hundred   FLOAT,
    excess_mortality_cumulative           FLOAT,
    CONSTRAINT pk_fact PRIMARY KEY (iso_code, [date]),
    CONSTRAINT fk_fact_country FOREIGN KEY (iso_code)
        REFERENCES dbo.dim_country (iso_code)
);
GO

/* Recoveries kept as a separate fact — different source (JHU), different
   coverage window (ends mid-2021), and lower reliability. Do NOT blend it into
   the main fact without the caveats documented in the README. */
IF OBJECT_ID('dbo.fact_recoveries', 'U') IS NOT NULL DROP TABLE dbo.fact_recoveries;
GO
CREATE TABLE dbo.fact_recoveries (
    iso_code               VARCHAR(10) NOT NULL,
    [date]                 DATE        NOT NULL,
    recovered_cumulative   FLOAT,
    new_recovered          FLOAT,
    CONSTRAINT pk_recov PRIMARY KEY (iso_code, [date])
);
GO

/* Helpful indexes for the analysis queries */
CREATE INDEX ix_fact_date ON dbo.fact_covid_daily ([date]);
CREATE INDEX ix_fact_iso  ON dbo.fact_covid_daily (iso_code);
GO
