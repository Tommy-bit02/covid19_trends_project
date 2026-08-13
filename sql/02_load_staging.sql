/* ============================================================================
   COVID-19 Trends Analysis — 02. Load staging
   Loads the cleaned CSVs (produced by the ETL) into staging tables.

   NOTE: The Python ETL already applies the cleaning rules and writes
   data/clean/*.csv. You can either:
     (A) load those clean CSVs straight into the FACT tables, skipping 03, or
     (B) load the RAW owid-covid-data.csv into stg.owid and let 03 do the work.
   This script shows path (A) using the clean files — the simplest to reproduce.
   Adjust the file paths to wherever you placed the /data/clean folder.
   ============================================================================ */

USE covid;
GO

/* ---------- SQL SERVER (BULK INSERT) ---------------------------------------
   FIRSTROW=2 skips the header. Requires the SQL Server service account to have
   read access to the file path. */

TRUNCATE TABLE stg.owid;
BULK INSERT stg.owid
FROM 'C:\covid_project\data\clean\fact_covid_daily.csv'
WITH (FORMAT='CSV', FIRSTROW=2, FIELDTERMINATOR=',', ROWTERMINATOR='0x0a',
      TABLOCK, KEEPNULLS);
GO

TRUNCATE TABLE stg.recovered;
BULK INSERT stg.recovered
FROM 'C:\covid_project\data\clean\fact_recoveries.csv'
WITH (FORMAT='CSV', FIRSTROW=2, FIELDTERMINATOR=',', ROWTERMINATOR='0x0a',
      TABLOCK, KEEPNULLS);
GO

/* dim_country loads directly to the dimension table */
TRUNCATE TABLE dbo.dim_country;
BULK INSERT dbo.dim_country
FROM 'C:\covid_project\data\clean\dim_country.csv'
WITH (FORMAT='CSV', FIRSTROW=2, FIELDTERMINATOR=',', ROWTERMINATOR='0x0a',
      TABLOCK, KEEPNULLS);
GO

/* ---------- POSTGRESQL EQUIVALENT (\copy) ----------------------------------
   Run these from psql instead of the BULK INSERT blocks above:

   \copy stg.owid          FROM 'data/clean/fact_covid_daily.csv' CSV HEADER;
   \copy stg.recovered     FROM 'data/clean/fact_recoveries.csv'  CSV HEADER;
   \copy dbo.dim_country   FROM 'data/clean/dim_country.csv'       CSV HEADER;
   -------------------------------------------------------------------------- */

/* Row-count check after load */
SELECT 'stg.owid'      AS tbl, COUNT(*) AS rows FROM stg.owid
UNION ALL SELECT 'stg.recovered', COUNT(*) FROM stg.recovered
UNION ALL SELECT 'dim_country',   COUNT(*) FROM dbo.dim_country;
GO
