"""
COVID-19 Trends Project — ETL
Mirrors the SQL transformation layer (03_clean_transform.sql) so the CSV/Excel
deliverables match what SQL Server would produce.

Inputs  : data/owid-covid-data.csv, data/jhu_recovered_global.csv
Outputs : data/clean/dim_country.csv
          data/clean/fact_covid_daily.csv      (full grain, for Power BI/SQL)
          data/clean/fact_recoveries.csv        (JHU recoveries, early pandemic)
          data/clean/agg_global_daily.csv       (Excel)
          data/clean/agg_country_monthly.csv    (Excel)
          data/clean/agg_country_summary.csv    (Excel)
          data/clean/agg_continent_monthly.csv  (Excel)
"""
import os
import numpy as np
import pandas as pd
import country_converter as coco

RAW = "data"
OUT = "data/clean"
os.makedirs(OUT, exist_ok=True)

# ----------------------------------------------------------------------------
# 1. LOAD OWID
# ----------------------------------------------------------------------------
print("Loading OWID ...")
usecols = [
    "iso_code", "continent", "location", "date",
    "total_cases", "new_cases", "new_cases_smoothed",
    "total_deaths", "new_deaths", "new_deaths_smoothed",
    "total_cases_per_million", "new_cases_smoothed_per_million",
    "total_deaths_per_million", "new_deaths_smoothed_per_million",
    "reproduction_rate", "icu_patients", "hosp_patients",
    "total_vaccinations", "people_vaccinated", "people_fully_vaccinated",
    "total_boosters", "new_vaccinations_smoothed",
    "people_vaccinated_per_hundred", "people_fully_vaccinated_per_hundred",
    "total_boosters_per_hundred",
    "excess_mortality", "excess_mortality_cumulative",
    "population_density", "median_age", "gdp_per_capita",
    "life_expectancy", "human_development_index",
    "hospital_beds_per_thousand", "population",
]
owid = pd.read_csv(f"{RAW}/owid-covid-data.csv", usecols=usecols, low_memory=False)
owid["date"] = pd.to_datetime(owid["date"])
print(f"  raw OWID rows: {len(owid):,}")

# OWID mixes real countries with aggregates (World, continents, income groups).
# Aggregates carry no `continent` value and/or an OWID_ iso_code prefix.
is_aggregate = owid["iso_code"].str.startswith("OWID_", na=True)
countries = owid[~is_aggregate].copy()
print(f"  country-level rows: {len(countries):,}")
print(f"  distinct countries: {countries['iso_code'].nunique()}")

# ----------------------------------------------------------------------------
# 2. DIMENSION TABLE (one row per country, latest non-null attributes)
# ----------------------------------------------------------------------------
static_cols = ["iso_code", "location", "continent", "population",
               "population_density", "median_age", "gdp_per_capita",
               "life_expectancy", "human_development_index",
               "hospital_beds_per_thousand"]
dim = (countries[static_cols]
       .sort_values("iso_code")
       .groupby("iso_code", as_index=False)
       .first())

# Derived dimension: GDP-per-capita income tier (quartiles) for grouped analysis
gdp = dim["gdp_per_capita"]
dim["income_tier"] = pd.cut(
    gdp, bins=[-np.inf, gdp.quantile(.25), gdp.quantile(.5),
              gdp.quantile(.75), np.inf],
    labels=["Low", "Lower-middle", "Upper-middle", "High"])
dim.to_csv(f"{OUT}/dim_country.csv", index=False)
print(f"  dim_country rows: {len(dim)}")

# ----------------------------------------------------------------------------
# 3. FACT TABLE (country x day) with cleaning + derived metrics
#    Cleaning rules (identical to 03_clean_transform.sql):
#      - new_cases / new_deaths clamped at 0 (remove negative reporting corrections)
#      - 7-day rolling average recomputed where OWID smoothed value is null
#      - case_fatality_rate = total_deaths / total_cases (guarded)
# ----------------------------------------------------------------------------
fact = countries.copy()
fact = fact.sort_values(["iso_code", "date"])

# Clamp negative daily counts (reporting corrections) to 0
fact["new_cases_clean"] = fact["new_cases"].clip(lower=0)
fact["new_deaths_clean"] = fact["new_deaths"].clip(lower=0)

# 7-day rolling averages per country (fallback compute)
grp = fact.groupby("iso_code", group_keys=False)
fact["new_cases_7d_avg"] = grp["new_cases_clean"].apply(
    lambda s: s.rolling(7, min_periods=1).mean())
fact["new_deaths_7d_avg"] = grp["new_deaths_clean"].apply(
    lambda s: s.rolling(7, min_periods=1).mean())

# Case fatality rate (guard divide-by-zero)
fact["case_fatality_rate"] = np.where(
    fact["total_cases"].fillna(0) > 0,
    fact["total_deaths"] / fact["total_cases"], np.nan)

fact_cols = [
    "iso_code", "location", "continent", "date",
    "total_cases", "new_cases_clean", "new_cases_7d_avg", "total_cases_per_million",
    "new_cases_smoothed_per_million",
    "total_deaths", "new_deaths_clean", "new_deaths_7d_avg", "total_deaths_per_million",
    "new_deaths_smoothed_per_million", "case_fatality_rate",
    "reproduction_rate", "icu_patients", "hosp_patients",
    "total_vaccinations", "people_vaccinated", "people_fully_vaccinated",
    "total_boosters", "new_vaccinations_smoothed",
    "people_vaccinated_per_hundred", "people_fully_vaccinated_per_hundred",
    "total_boosters_per_hundred",
    "excess_mortality", "excess_mortality_cumulative", "population",
]
fact = fact[fact_cols].rename(columns={
    "new_cases_clean": "new_cases",
    "new_deaths_clean": "new_deaths"})
fact.to_csv(f"{OUT}/fact_covid_daily.csv", index=False)
print(f"  fact_covid_daily rows: {len(fact):,}")

# ----------------------------------------------------------------------------
# 4. RECOVERIES (JHU) — melt wide->long, aggregate provinces, map to ISO3
# ----------------------------------------------------------------------------
print("Processing JHU recoveries ...")
jhu = pd.read_csv(f"{RAW}/jhu_recovered_global.csv")
id_cols = ["Province/State", "Country/Region", "Lat", "Long"]
date_cols = [c for c in jhu.columns if c not in id_cols]
long = jhu.melt(id_vars=["Country/Region"], value_vars=date_cols,
                var_name="date", value_name="recovered_cumulative")
long["date"] = pd.to_datetime(long["date"], format="%m/%d/%y")
# sum province-level rows up to country
long = (long.groupby(["Country/Region", "date"], as_index=False)["recovered_cumulative"]
        .sum())
# map country name -> ISO3
names = long["Country/Region"].unique().tolist()
iso_map = dict(zip(names, coco.convert(names, to="ISO3", not_found=None)))
long["iso_code"] = long["Country/Region"].map(iso_map)
long = long[long["iso_code"].notna()].copy()
long = long.sort_values(["iso_code", "date"])
# daily new recoveries (clamp negatives)
long["new_recovered"] = (long.groupby("iso_code")["recovered_cumulative"]
                         .diff().clip(lower=0))
# JHU stopped meaningful recovery reporting in 2021; keep only where data is live (>0 globally)
recov = long[["iso_code", "Country/Region", "date",
              "recovered_cumulative", "new_recovered"]].rename(
              columns={"Country/Region": "jhu_country"})
recov.to_csv(f"{OUT}/fact_recoveries.csv", index=False)
last_live = long[long["recovered_cumulative"] > 0]["date"].max()
print(f"  fact_recoveries rows: {len(recov):,}")
print(f"  last date with non-zero global recoveries: {last_live.date()}")

# ----------------------------------------------------------------------------
# 5. AGGREGATES FOR EXCEL
# ----------------------------------------------------------------------------
print("Building Excel aggregates ...")

# 5a. Global daily (sum across countries)
gd = (fact.groupby("date", as_index=False)
      .agg(new_cases=("new_cases", "sum"),
           new_deaths=("new_deaths", "sum"),
           new_vaccinations=("new_vaccinations_smoothed", "sum")))
gd["new_cases_7d_avg"] = gd["new_cases"].rolling(7, min_periods=1).mean()
gd["new_deaths_7d_avg"] = gd["new_deaths"].rolling(7, min_periods=1).mean()
gd["total_cases"] = gd["new_cases"].cumsum()
gd["total_deaths"] = gd["new_deaths"].cumsum()
gd = gd[gd["date"] <= "2024-08-31"]  # trim ultra-sparse tail
gd.to_csv(f"{OUT}/agg_global_daily.csv", index=False)

# 5b. Country x month
fm = fact.copy()
fm["month"] = fm["date"].dt.to_period("M").dt.to_timestamp()
cm = (fm.groupby(["iso_code", "location", "continent", "month"], as_index=False)
      .agg(new_cases=("new_cases", "sum"),
           new_deaths=("new_deaths", "sum"),
           avg_reproduction_rate=("reproduction_rate", "mean"),
           people_fully_vaccinated_per_hundred=("people_fully_vaccinated_per_hundred", "max")))
cm.to_csv(f"{OUT}/agg_country_monthly.csv", index=False)

# 5c. Continent x month
km = (fm.groupby(["continent", "month"], as_index=False)
      .agg(new_cases=("new_cases", "sum"),
           new_deaths=("new_deaths", "sum")))
km.to_csv(f"{OUT}/agg_continent_monthly.csv", index=False)

# 5d. Country summary (latest cumulative + peaks)
summary = (fact.groupby(["iso_code", "location", "continent"], as_index=False)
           .agg(total_cases=("total_cases", "max"),
                total_deaths=("total_deaths", "max"),
                population=("population", "max"),
                peak_daily_cases_7d=("new_cases_7d_avg", "max"),
                peak_daily_deaths_7d=("new_deaths_7d_avg", "max"),
                pct_fully_vaccinated=("people_fully_vaccinated_per_hundred", "max")))
summary["cases_per_100k"] = summary["total_cases"] / summary["population"] * 1e5
summary["deaths_per_100k"] = summary["total_deaths"] / summary["population"] * 1e5
summary["case_fatality_rate_pct"] = np.where(
    summary["total_cases"] > 0,
    summary["total_deaths"] / summary["total_cases"] * 100, np.nan)
summary = summary[summary["population"] >= 1_000_000]  # focus on countries >=1M
summary = summary.sort_values("total_cases", ascending=False)
summary.to_csv(f"{OUT}/agg_country_summary.csv", index=False)

print("\nDone. Files in", OUT)
for f in sorted(os.listdir(OUT)):
    sz = os.path.getsize(f"{OUT}/{f}") / 1e6
    print(f"  {f:32s} {sz:6.2f} MB")
