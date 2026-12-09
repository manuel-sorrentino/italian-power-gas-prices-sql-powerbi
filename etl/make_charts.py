"""Static charts for the README (Power BI holds the interactive version)."""
import os
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
R = lambda n: pd.read_csv(os.path.join(ROOT, "results", n))
OUT = os.path.join(ROOT, "docs", "img")
os.makedirs(OUT, exist_ok=True)
BLUE, ORANGE, AQUA = "#257de0", "#f47230", "#00b894"
TXT, TXT2, GRID = "#191919", "#666666", "#e6e6e6"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10, "axes.edgecolor": GRID,
                     "axes.labelcolor": TXT2, "xtick.color": TXT2, "ytick.color": TXT2,
                     "axes.spines.top": False, "axes.spines.right": False})


def finish(ax, title, subtitle, fname, src="Source: GME, MGP and MGP-GAS historical data. Author's elaboration."):
    ax.grid(axis="y", color=GRID, lw=0.8)
    ax.set_axisbelow(True)
    fig = ax.figure
    fig.text(0.01, 0.97, title, fontsize=13, weight="bold", color=TXT, va="top")
    fig.text(0.01, 0.91, subtitle, fontsize=10, color=TXT2, va="top")
    fig.text(0.01, 0.01, src, fontsize=8, color=TXT2)
    fig.subplots_adjust(top=0.80, bottom=0.14, left=0.08, right=0.90)
    fig.savefig(os.path.join(OUT, fname), dpi=150)
    plt.close(fig)


# 1. Monthly PUN vs gas fuel cost
m = R("03_monthly_pun_gas.csv")
m["d"] = pd.to_datetime(m.year_month)
fig, ax = plt.subplots(figsize=(10, 4.8))
ax.plot(m.d, m.pun_base, color=BLUE, lw=2)
ax.plot(m.d, m.gas_fuel_cost_per_mwh_el, color=ORANGE, lw=2)
ax.text(m.d.iloc[-1] + pd.Timedelta(days=15), m.pun_base.iloc[-1] + 8, "PUN baseload", color=TXT, va="center", fontsize=9)
ax.text(m.d.iloc[-1] + pd.Timedelta(days=15), m.gas_fuel_cost_per_mwh_el.iloc[-1] - 8, "Gas fuel cost\n(PSV / 52%)", color=TXT, va="center", fontsize=9)
pk = m.loc[m.pun_base.idxmax()]
ax.annotate(f"{pk.year_month}: {pk.pun_base:.0f} €/MWh", (pk.d, pk.pun_base), xytext=(25, -5),
            textcoords="offset points", fontsize=9, color=TXT)
ax.set_ylabel("€/MWh (electric)")
ax.set_ylim(0)
finish(ax, "Italian power price followed gas almost one-for-one",
       "Monthly average PUN vs the fuel cost of a 52%-efficient gas plant, 2021-2025", "01_pun_vs_gas.png")

# 2. Hourly profile
h = R("05_hourly_profile.csv")
fig, ax = plt.subplots(figsize=(10, 4.8))
for y, c in [(2021, ORANGE), (2023, AQUA), (2025, BLUE)]:
    s = h[h.year == y]
    ax.plot(s.hour, s.shape_index, color=c, lw=2)
    ax.text(24.4, s.shape_index.iloc[-1], str(y), color=TXT, va="center", fontsize=9)
ax.axhline(1, color=TXT2, lw=0.8, ls=":")
ax.set_xticks(range(1, 25, 2))
ax.set_xlabel("Hour of day")
ax.set_ylabel("Hourly PUN / yearly average")
finish(ax, "Solar is carving a midday dip into the daily price curve",
       "Average PUN by hour as a share of the yearly average (1.0 = average)", "02_hourly_shape.png")

# 3. Marginal technology
t = R("07_marginal_technology.csv")
t["grp"] = t.technology.map(lambda x: "Gas (CCGT)" if x == "Ccgt" else "Set via market coupling" if x == "MC"
                             else "Hydro" if str(x).startswith("I.") else "Other")
p = t.pivot_table(index="year", columns="grp", values="share_pct", aggfunc="sum")[
    ["Gas (CCGT)", "Set via market coupling", "Hydro", "Other"]]
fig, ax = plt.subplots(figsize=(10, 4.8))
cols = [BLUE, ORANGE, AQUA, "#b3b3b3"]
bottom = pd.Series(0.0, index=p.index)
for c, col in zip(p.columns, cols):
    ax.bar(p.index, p[c], bottom=bottom, color=col, width=0.6, edgecolor="white", linewidth=2, label=c)
    for x in p.index:
        if p.loc[x, c] >= 8:
            ax.text(x, bottom[x] + p.loc[x, c] / 2, f"{p.loc[x, c]:.0f}%", ha="center", va="center",
                    color="white", fontsize=9, weight="bold")
    bottom += p[c]
ax.set_ylim(0, 100)
ax.set_ylabel("% of hours")
ax.legend(frameon=False, loc="upper left", bbox_to_anchor=(1.0, 1.0), fontsize=9)
fig.subplots_adjust(right=0.78)
ax.grid(axis="y", color=GRID, lw=0.8); ax.set_axisbelow(True)
fig.text(0.01, 0.97, "Gas sets the price in the North most of the time", fontsize=13, weight="bold", color=TXT, va="top")
fig.text(0.01, 0.91, "Marginal technology in the NORD zone, share of hours per year", fontsize=10, color=TXT2, va="top")
fig.text(0.01, 0.01, "Source: GME, MGP historical data (ITM). Author's elaboration.", fontsize=8, color=TXT2)
fig.subplots_adjust(top=0.80, bottom=0.14, left=0.08, right=0.72)
fig.savefig(os.path.join(OUT, "03_marginal_technology.png"), dpi=150)
plt.close(fig)
print(p.round(1))
