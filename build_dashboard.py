"""Build an interactive single-page dashboard (Plotly) -> docs/dashboard.html
Host on GitHub Pages or open locally. Hover, zoom, and toggle series."""
import pandas as pd, numpy as np
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import plotly.io as pio

NAVY="#1F3864"; RED="#C0392B"; TEAL="#149E9E"; ORANGE="#E67E22"
GREEN="#27AE60"; PURPLE="#7D3C98"; GREY="#7F8C8D"
PAL=[NAVY,RED,TEAL,ORANGE,GREEN,PURPLE,"#2980B9","#D4AC0D"]

gd   = pd.read_csv("data/clean/agg_global_daily.csv", parse_dates=["date"])
fact = pd.read_csv("data/clean/fact_covid_daily.csv", parse_dates=["date"])
summ = pd.read_csv("data/clean/agg_country_summary.csv")
vax  = pd.read_csv("data/clean/_xl_vax.csv")

def wrap(fig, h=430):
    fig.update_layout(template="plotly_white", height=h,
                      margin=dict(l=60,r=30,t=55,b=45),
                      font=dict(family="Georgia, 'Times New Roman', serif", size=13),
                      title_font=dict(size=18, color=NAVY),
                      legend=dict(orientation="h", y=-0.18))
    return pio.to_html(fig, include_plotlyjs=False, full_html=False,
                       config={"displayModeBar":"hover","responsive":True})

blocks=[]

# 1. Cases & deaths (dual axis, toggleable)
f = make_subplots(specs=[[{"secondary_y":True}]])
f.add_trace(go.Scatter(x=gd["date"], y=gd["new_cases_7d_avg"], name="New cases (7d avg)",
                       line=dict(color=NAVY,width=2), fill="tozeroy",
                       fillcolor="rgba(31,56,100,0.12)"), secondary_y=False)
f.add_trace(go.Scatter(x=gd["date"], y=gd["new_deaths_7d_avg"], name="New deaths (7d avg)",
                       line=dict(color=RED,width=2)), secondary_y=True)
f.update_yaxes(title_text="New cases/day", secondary_y=False)
f.update_yaxes(title_text="New deaths/day", secondary_y=True, showgrid=False)
f.update_layout(title="Global cases and deaths over time",
                hovermode="x unified")
blocks.append(("Cases &amp; deaths",
    "Every wave in cases is echoed by a smaller, delayed wave in deaths. Drag to zoom; "
    "double-click to reset; click a legend item to hide it.", wrap(f)))

# 2. Case fatality rate
g = fact.groupby("date").agg(tc=("total_cases","sum"), td=("total_deaths","sum")).reset_index()
g["cfr"]=np.where(g["tc"]>0, g["td"]/g["tc"]*100, np.nan)
g=g[g["date"]>="2020-03-01"]
f=go.Figure(go.Scatter(x=g["date"], y=g["cfr"], line=dict(color=PURPLE,width=2.5),
                       hovertemplate="%{x|%b %Y}<br>CFR: %{y:.2f}%<extra></extra>"))
f.update_layout(title="Global case-fatality rate over time",
                yaxis_title="Deaths as % of confirmed cases")
blocks.append(("Case-fatality rate",
    "The share of confirmed cases ending in death. Very high early on (limited testing), "
    "then falling as testing widened and vaccines and treatment improved.", wrap(f)))

# 3. Vaccination rollout (multi-country, interactive legend)
sel=["United States","United Kingdom","Germany","Brazil","India","South Africa","Nigeria","Japan"]
f=go.Figure()
for i,loc in enumerate(sel):
    d=fact[(fact["location"]==loc)&fact["people_fully_vaccinated_per_hundred"].notna()]
    d=d[d["date"]<="2023-06-30"]
    f.add_trace(go.Scatter(x=d["date"], y=d["people_fully_vaccinated_per_hundred"],
                name=loc, line=dict(color=PAL[i%len(PAL)],width=2)))
f.update_layout(title="Share of population fully vaccinated",
                yaxis_title="% fully vaccinated", yaxis_range=[0,100])
blocks.append(("Vaccination rollout",
    "How fast each country reached full coverage. Click countries in the legend to isolate them.", wrap(f)))

# 4. Deaths per 100k (top 20 bar)
top=summ.dropna(subset=["deaths_per_100k"]).nlargest(20,"deaths_per_100k").iloc[::-1]
f=go.Figure(go.Bar(x=top["deaths_per_100k"], y=top["location"], orientation="h",
                   marker_color=RED, marker_line_width=0,
                   hovertemplate="%{y}<br>%{x:.0f} per 100k<extra></extra>"))
f.update_layout(title="Deaths per 100,000 — top 20 countries (pop ≥ 1M)",
                xaxis_title="Deaths per 100,000")
blocks.append(("Mortality burden",
    "Per-capita mortality lets small and large countries be compared fairly. "
    "Peru leads by a wide margin.", wrap(f, h=560)))

# 5. Vaccination equity
order=["High","Upper-middle","Lower-middle","Low"]
vt=vax.groupby("income_tier")["pct_fully_vaccinated"].mean().reindex(order)
f=go.Figure(go.Bar(x=vt.index, y=vt.values, marker_color=[GREEN,TEAL,ORANGE,RED],
                   text=[f"{v:.1f}%" for v in vt.values], textposition="outside",
                   hovertemplate="%{x}<br>%{y:.1f}% fully vaccinated<extra></extra>"))
f.update_layout(title="The vaccination equity gap by income tier",
                yaxis_title="Avg % fully vaccinated", yaxis_range=[0,90])
blocks.append(("Equity gap",
    "Average final coverage by GDP-per-capita quartile — a ~40-point gap between "
    "the richest and poorest country groups.", wrap(f, h=420)))

# ---- assemble page ----
cards="\n".join(f"""
  <section class="card">
    <h2>{title}</h2>
    <p class="desc">{desc}</p>
    {html}
  </section>""" for title,desc,html in blocks)

page=f"""<!DOCTYPE html>
<html lang="en"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>COVID-19 Trends — Interactive Dashboard</title>
<script src="https://cdn.plot.ly/plotly-2.35.2.min.js" charset="utf-8"></script>
<style>
  :root{{--navy:#1F3864;--ink:#222;--muted:#666;--band:#EEF2F8;}}
  *{{box-sizing:border-box;}}
  body{{margin:0;font-family:Georgia,'Times New Roman',serif;color:var(--ink);
        background:#F7F9FC;line-height:1.5;}}
  header{{background:var(--navy);color:#fff;padding:38px 24px;}}
  header .wrap{{max-width:1040px;margin:0 auto;}}
  header h1{{margin:0 0 6px;font-size:30px;}}
  header p{{margin:0;opacity:.85;font-size:15px;}}
  main{{max-width:1040px;margin:0 auto;padding:26px 18px 60px;}}
  .card{{background:#fff;border:1px solid #E1E8F0;border-radius:10px;padding:20px 22px;
         margin:22px 0;box-shadow:0 1px 4px rgba(31,56,100,.06);}}
  .card h2{{margin:0 0 4px;color:var(--navy);font-size:21px;}}
  .desc{{margin:0 0 12px;color:var(--muted);font-size:14px;}}
  .note{{max-width:1040px;margin:0 auto;padding:0 18px;color:var(--muted);font-size:13px;}}
  footer{{max-width:1040px;margin:0 auto;padding:24px 18px 50px;color:var(--muted);font-size:13px;
          border-top:1px solid #E1E8F0;}}
  a{{color:var(--navy);}}
</style></head>
<body>
<header><div class="wrap">
  <h1>COVID-19 Trends — Interactive Dashboard</h1>
  <p>Cases · deaths · vaccinations · recoveries — hover any chart for details, drag to zoom, click legend items to toggle.</p>
</div></header>
<main>
  <p class="note">Data: Our World in Data / WHO and Johns Hopkins CSSE. Global cumulative
  ≈ 770.7M cases and ≈ 7.0M deaths, consistent with published WHO totals.</p>
  {cards}
  <footer>
    Built with Python, SQL, Excel and Power BI. Recoveries are shown elsewhere as an
    early-pandemic metric only (reliable reporting ends mid-2021). See the project README
    for full methodology and sources.
  </footer>
</main>
</body></html>"""

with open("docs/dashboard.html","w") as fh:
    fh.write(page)
print("Saved docs/dashboard.html  ({:.0f} KB)".format(len(page)/1024))
