"""Generate a suite of static charts (PNG) for the README and portfolio.
All charts built from the cleaned real data. Saved to charts/."""
import os
import pandas as pd, numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
from matplotlib.dates import DateFormatter

os.makedirs("charts", exist_ok=True)
plt.rcParams.update({
    "font.family": "DejaVu Sans", "font.size": 11,
    "axes.titlesize": 14, "axes.titleweight": "bold",
    "axes.spines.top": False, "axes.spines.right": False,
    "axes.grid": True, "grid.alpha": 0.25, "grid.linestyle": "-",
    "figure.dpi": 130, "savefig.bbox": "tight", "savefig.facecolor": "white",
})
NAVY="#1F3864"; RED="#C0392B"; TEAL="#149E9E"; ORANGE="#E67E22"
GREEN="#27AE60"; PURPLE="#7D3C98"; GREY="#7F8C8D"
PALETTE=[NAVY,RED,TEAL,ORANGE,GREEN,PURPLE,"#2980B9","#D4AC0D"]

def millions(x,_): return f"{x/1e6:.1f}M" if x>=1e6 else (f"{x/1e3:.0f}K" if x>=1e3 else f"{x:.0f}")
def save(fig,name):
    fig.savefig(f"charts/{name}.png"); plt.close(fig); print("  charts/"+name+".png")

gd = pd.read_csv("data/clean/agg_global_daily.csv", parse_dates=["date"])
summ = pd.read_csv("data/clean/agg_country_summary.csv")
fact = pd.read_csv("data/clean/fact_covid_daily.csv", parse_dates=["date"])
vax = pd.read_csv("data/clean/_xl_vax.csv")
recov = pd.read_csv("data/clean/fact_recoveries.csv", parse_dates=["date"])
dim = pd.read_csv("data/clean/dim_country.csv")

print("Building charts ...")

# 1. Global new cases (7-day avg) with wave annotations
fig, ax = plt.subplots(figsize=(11,5))
ax.fill_between(gd["date"], gd["new_cases_7d_avg"], color=NAVY, alpha=0.15)
ax.plot(gd["date"], gd["new_cases_7d_avg"], color=NAVY, lw=1.8)
peak = gd.loc[gd["new_cases_7d_avg"].idxmax()]
ax.annotate(f"Peak wave\n{peak['date']:%b %Y}\n{peak['new_cases_7d_avg']/1e6:.1f}M/day",
            xy=(peak["date"], peak["new_cases_7d_avg"]),
            xytext=(peak["date"]-pd.Timedelta(days=330), peak["new_cases_7d_avg"]*0.82),
            fontsize=10, ha="center",
            arrowprops=dict(arrowstyle="->", color=GREY))
ax.set_title("Global daily new COVID-19 cases (7-day average)")
ax.set_ylabel("New cases per day"); ax.set_xlabel("")
ax.yaxis.set_major_formatter(mticker.FuncFormatter(millions))
ax.xaxis.set_major_formatter(DateFormatter("%b %Y"))
fig.autofmt_xdate()
save(fig,"01_global_cases")

# 2. Global new deaths (7-day avg)
fig, ax = plt.subplots(figsize=(11,5))
ax.fill_between(gd["date"], gd["new_deaths_7d_avg"], color=RED, alpha=0.15)
ax.plot(gd["date"], gd["new_deaths_7d_avg"], color=RED, lw=1.8)
ax.set_title("Global daily new COVID-19 deaths (7-day average)")
ax.set_ylabel("Deaths per day"); ax.set_xlabel("")
ax.yaxis.set_major_formatter(mticker.FuncFormatter(millions))
ax.xaxis.set_major_formatter(DateFormatter("%b %Y"))
fig.autofmt_xdate()
save(fig,"02_global_deaths")

# 3. Case fatality rate over time (global)
g = fact.groupby("date").agg(tc=("total_cases","sum"), td=("total_deaths","sum")).reset_index()
g["cfr"] = np.where(g["tc"]>0, g["td"]/g["tc"]*100, np.nan)
g = g[g["date"]>="2020-03-01"]
fig, ax = plt.subplots(figsize=(11,5))
ax.plot(g["date"], g["cfr"], color=PURPLE, lw=2)
ax.set_title("Global case-fatality rate over time")
ax.set_ylabel("Deaths as % of confirmed cases"); ax.set_xlabel("")
ax.yaxis.set_major_formatter(mticker.PercentFormatter(decimals=0))
ax.xaxis.set_major_formatter(DateFormatter("%b %Y"))
ax.annotate("Early CFR inflated by\nlimited testing", xy=(pd.Timestamp("2020-05-01"), 7),
            xytext=(pd.Timestamp("2020-10-01"), 6.2), fontsize=9, color=GREY,
            arrowprops=dict(arrowstyle="->", color=GREY))
fig.autofmt_xdate()
save(fig,"03_case_fatality_rate")

# 4. Top 15 countries by deaths per 100k
top = summ.dropna(subset=["deaths_per_100k"]).nlargest(15,"deaths_per_100k").iloc[::-1]
fig, ax = plt.subplots(figsize=(10,6.5))
bars = ax.barh(top["location"], top["deaths_per_100k"], color=RED, alpha=0.85)
ax.bar_label(bars, fmt="%.0f", padding=3, fontsize=9)
ax.set_title("Deaths per 100,000 — top 15 countries (population ≥ 1M)")
ax.set_xlabel("Deaths per 100,000 people"); ax.grid(axis="y")
ax.margins(x=0.12)
save(fig,"04_deaths_per_100k")

# 5. Vaccination rollout curves
sel = ["United States","United Kingdom","Germany","Brazil","India","South Africa","Nigeria","Japan"]
fig, ax = plt.subplots(figsize=(11,5.5))
for i,loc in enumerate(sel):
    d = fact[(fact["location"]==loc) & fact["people_fully_vaccinated_per_hundred"].notna()]
    d = d[d["date"]<="2023-06-30"]
    if len(d): ax.plot(d["date"], d["people_fully_vaccinated_per_hundred"], lw=1.9,
                       color=PALETTE[i%len(PALETTE)], label=loc)
ax.set_title("Share of population fully vaccinated over time")
ax.set_ylabel("% fully vaccinated"); ax.set_xlabel("")
ax.set_ylim(0,100)
ax.xaxis.set_major_formatter(DateFormatter("%b %Y"))
ax.legend(fontsize=9, ncol=2, frameon=False)
fig.autofmt_xdate()
save(fig,"05_vaccination_rollout")

# 6. Vaccination equity by income tier
order=["High","Upper-middle","Lower-middle","Low"]
vt = (vax.groupby("income_tier")["pct_fully_vaccinated"].mean().reindex(order))
fig, ax = plt.subplots(figsize=(8,5))
bars = ax.bar(vt.index, vt.values, color=[GREEN,TEAL,ORANGE,RED], alpha=0.9)
ax.bar_label(bars, fmt="%.1f%%", padding=3, fontsize=10)
ax.set_title("The vaccination equity gap: coverage by income tier")
ax.set_ylabel("Avg % fully vaccinated"); ax.set_ylim(0,90)
ax.grid(axis="x")
ax.text(0.5,-0.18,"Income tier by GDP-per-capita quartile",transform=ax.transAxes,
        ha="center",fontsize=9,color=GREY)
save(fig,"06_vaccination_equity")

# 7. Cases vs deaths dual axis (global, shows lag)
fig, ax = plt.subplots(figsize=(11,5.5))
ax.plot(gd["date"], gd["new_cases_7d_avg"], color=NAVY, lw=1.7, label="New cases (7d avg)")
ax.set_ylabel("New cases per day", color=NAVY)
ax.tick_params(axis="y", labelcolor=NAVY)
ax.yaxis.set_major_formatter(mticker.FuncFormatter(millions))
ax2 = ax.twinx(); ax2.grid(False)
ax2.plot(gd["date"], gd["new_deaths_7d_avg"], color=RED, lw=1.7, label="New deaths (7d avg)")
ax2.set_ylabel("New deaths per day", color=RED); ax2.tick_params(axis="y", labelcolor=RED)
ax2.yaxis.set_major_formatter(mticker.FuncFormatter(millions))
ax.set_title("Cases vs deaths — deaths trail each wave")
ax.xaxis.set_major_formatter(DateFormatter("%b %Y"))
fig.autofmt_xdate()
save(fig,"07_cases_vs_deaths")

# 8. Recoveries data availability (visualize the caveat)
rc = recov.groupby("date")["recovered_cumulative"].sum().reset_index()
rc = rc[rc["date"]<="2022-06-30"]
fig, ax = plt.subplots(figsize=(11,5))
ax.plot(rc["date"], rc["recovered_cumulative"], color=GREEN, lw=1.9)
cut = pd.Timestamp("2021-08-04")
ax.axvline(cut, color=GREY, ls="--", lw=1.2)
ax.annotate("Reporting collapses\n(most countries stop ~Aug 2021)",
            xy=(cut, rc["recovered_cumulative"].max()*0.55),
            xytext=(pd.Timestamp("2020-06-01"), rc["recovered_cumulative"].max()*0.8),
            fontsize=9, color=GREY, arrowprops=dict(arrowstyle="->", color=GREY))
ax.set_title("Why recoveries can't be trended: reported recoveries over time")
ax.set_ylabel("Cumulative recovered (reported)"); ax.set_xlabel("")
ax.yaxis.set_major_formatter(mticker.FuncFormatter(millions))
ax.xaxis.set_major_formatter(DateFormatter("%b %Y"))
fig.autofmt_xdate()
save(fig,"08_recoveries_gap")

# 9. Continent comparison — total deaths
cc = (fact.groupby("continent").apply(lambda d: d.groupby("iso_code")["total_deaths"].max().sum())
      .sort_values(ascending=False))
fig, ax = plt.subplots(figsize=(9,5))
bars = ax.bar(cc.index, cc.values, color=NAVY, alpha=0.85)
ax.bar_label(bars, labels=[f"{v/1e6:.2f}M" for v in cc.values], padding=3, fontsize=9)
ax.set_title("Total reported COVID-19 deaths by continent")
ax.set_ylabel("Cumulative deaths"); ax.grid(axis="x")
ax.yaxis.set_major_formatter(mticker.FuncFormatter(millions))
plt.xticks(rotation=20, ha="right")
save(fig,"09_deaths_by_continent")

print("Done — 9 charts in charts/")
