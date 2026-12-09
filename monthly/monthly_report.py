"""Monthly snapshot of Italian power (MGP) and gas (MGP-GAS) prices from GME historical files.

Usage: python monthly_report.py YYYY-MM <dir with GME xlsx files> <output dir>
Needs the hourly MGP yearly files ("Anno YYYY_MM_60.xlsx" or "Anno YYYY_12.xlsx") for the
month's year and the previous year, and the MGP-GAS thermal-year files ("Annotermico*.xlsx").
Writes stats.json and chart.png.
"""
import sys, os, glob, json, re
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ZONES = ["NORD", "CNOR", "CSUD", "SUD", "CALA", "SICI", "SARD"]
ZNAME = {"NORD": "Nord", "CNOR": "Centro-Nord", "CSUD": "Centro-Sud", "SUD": "Sud", "CALA": "Calabria", "SICI": "Sicilia", "SARD": "Sardegna"}


def power_file(d, y):
    c = sorted(glob.glob(os.path.join(d, f"Anno {y}_*_60.xlsx"))) or sorted(glob.glob(os.path.join(d, f"Anno {y}_12.xlsx")))
    if not c:
        raise FileNotFoundError(f"No MGP file for {y} in {d}")
    return c[-1]


def read_power(d, y):
    f = power_file(d, y)
    p = pd.read_excel(f, sheet_name="Prezzi-Prices")
    p = p.rename(columns={p.columns[0]: "date", p.columns[1]: "hour"})
    p.columns = [str(c).strip() for c in p.columns]
    p = p.rename(columns={[c for c in p.columns if c.startswith("PUN")][0]: "PUN"})
    p["date"] = pd.to_datetime(p["date"].astype(str).str.strip(), format="%Y%m%d")
    t = pd.read_excel(f, sheet_name="ITM-MTI")
    t = t.rename(columns={t.columns[0]: "date", t.columns[1]: "hour"})
    if "N" in t.columns:
        t = t[t["N"] == 1]
    t["date"] = pd.to_datetime(t["date"].astype(str).str.strip(), format="%Y%m%d")
    p = p.merge(t[["date", "hour", "NORD"]].rename(columns={"NORD": "tech_nord"}), on=["date", "hour"], how="left")
    return p[["date", "hour", "PUN"] + ZONES + ["tech_nord"]]


def read_gas(d):
    out = []
    for f in sorted(glob.glob(os.path.join(d, "Annotermico*.xlsx"))):
        g = pd.read_excel(f, sheet_name="MGP-GAS - Negoziazione continua", header=None, skiprows=6).iloc[:, :2]
        g.columns = ["date", "gas"]
        g = g[g["date"].astype(str).str.fullmatch(r"\d{8}")]
        g["date"] = pd.to_datetime(g["date"].astype(str), format="%Y%m%d")
        g["gas"] = pd.to_numeric(g["gas"], errors="coerce")
        out.append(g)
    return pd.concat(out).drop_duplicates("date").set_index("date")["gas"]


def month_stats(p, gas, start):
    end = start + pd.offsets.MonthBegin(1)
    m = p[(p.date >= start) & (p.date < end)].copy()
    if m.empty:
        return None
    m["is_peak"] = (m.date.dt.weekday < 5) & m.hour.between(9, 20)
    g = gas[(gas.index >= start) & (gas.index < end)]
    daily = m.groupby("date")["PUN"].mean()
    h = m[m.hour <= 24].groupby("hour")["PUN"].mean()
    zones = {ZNAME[z]: round(m[z].mean() - m.PUN.mean(), 2) for z in ZONES}
    mx = m.loc[m.PUN.idxmax()]; mn = m.loc[m.PUN.idxmin()]
    return {
        "month": start.strftime("%Y-%m"),
        "hours": int(len(m)),
        "pun_avg": round(m.PUN.mean(), 2),
        "pun_peak": round(m.loc[m.is_peak, "PUN"].mean(), 2),
        "pun_offpeak": round(m.loc[~m.is_peak, "PUN"].mean(), 2),
        "pun_max": round(mx.PUN, 2), "pun_max_when": f"{mx.date:%d/%m} h{int(mx.hour)}",
        "pun_min": round(mn.PUN, 2), "pun_min_when": f"{mn.date:%d/%m} h{int(mn.hour)}",
        "gas_avg": round(g.mean(), 2) if len(g) else None,
        "spark_spread": round(m.PUN.mean() - g.mean() / 0.52, 2) if len(g) else None,
        "zone_spread_vs_pun": zones,
        "h14_vs_avg": round(h.loc[14] / h.mean(), 3),
        "peak_hour": int(h.idxmax()), "peak_hour_vs_avg": round(h.max() / h.mean(), 3),
        "ccgt_share_nord": round((m.tech_nord == "Ccgt").mean(), 3),
        "daily": {d.strftime("%Y-%m-%d"): round(v, 2) for d, v in daily.items()},
        "gas_daily": {d.strftime("%Y-%m-%d"): round(v, 2) for d, v in g.items()},
    }


def pct(a, b):
    return None if (a is None or b in (None, 0)) else round(100 * (a / b - 1), 1)


def main(month, d, out):
    os.makedirs(out, exist_ok=True)
    start = pd.Timestamp(month + "-01")
    years = sorted({start.year, (start - pd.offsets.MonthBegin(1)).year, start.year - 1})
    p = pd.concat([read_power(d, y) for y in years])
    gas = read_gas(d)
    cur = month_stats(p, gas, start)
    prev = month_stats(p, gas, start - pd.offsets.MonthBegin(1))
    yago = month_stats(p, gas, start - pd.DateOffset(years=1))
    res = {"current": cur,
           "vs_prev_month_pct": {"pun": pct(cur["pun_avg"], prev and prev["pun_avg"]), "gas": pct(cur["gas_avg"], prev and prev["gas_avg"])},
           "vs_year_ago_pct": {"pun": pct(cur["pun_avg"], yago and yago["pun_avg"]), "gas": pct(cur["gas_avg"], yago and yago["gas_avg"])},
           "prev": {k: prev[k] for k in ("month", "pun_avg", "gas_avg")} if prev else None,
           "year_ago": {k: yago[k] for k in ("month", "pun_avg", "gas_avg")} if yago else None}
    json.dump(res, open(os.path.join(out, "stats.json"), "w"), indent=2, ensure_ascii=False)

    # chart: daily PUN vs gas fuel cost
    dd = pd.Series(cur["daily"]); dd.index = pd.to_datetime(dd.index)
    gg = pd.Series(cur["gas_daily"]); gg.index = pd.to_datetime(gg.index)
    BLUE, ORANGE, TXT, TXT2, GRID = "#257de0", "#f47230", "#191919", "#666666", "#e6e6e6"
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 11, "axes.spines.top": False, "axes.spines.right": False,
                         "axes.edgecolor": GRID, "xtick.color": TXT2, "ytick.color": TXT2})
    fig, ax = plt.subplots(figsize=(12, 6.27), dpi=100)
    ax.plot(dd.index, dd.values, color=BLUE, lw=2.5)
    ax.plot(gg.index, gg.values / 0.52, color=ORANGE, lw=2.5)
    ax.text(dd.index[-1] + pd.Timedelta(hours=12), dd.values[-1], "PUN (media giornaliera)", color=TXT, va="center", fontsize=10)
    ax.text(gg.index[-1] + pd.Timedelta(hours=12), gg.values[-1] / 0.52, "Costo gas di una\ncentrale al 52%", color=TXT, va="center", fontsize=10)
    ax.set_ylim(0, max(dd.max(), (gg / 0.52).max()) * 1.15)
    ax.grid(axis="y", color=GRID); ax.set_axisbelow(True)
    ax.set_ylabel("€/MWh", color=TXT2)
    ax.xaxis.set_major_formatter(matplotlib.dates.DateFormatter("%d/%m"))
    mesi = ["gennaio", "febbraio", "marzo", "aprile", "maggio", "giugno", "luglio", "agosto", "settembre", "ottobre", "novembre", "dicembre"]
    title = f"Luce e gas in Italia – {mesi[start.month-1]} {start.year}"
    it = lambda x, f=".1f": format(x, f).replace(".", ",")
    sub = f"PUN medio {it(cur['pun_avg'])} €/MWh ({it(res['vs_prev_month_pct']['pun'], '+.1f')}% sul mese prima) · gas {it(cur['gas_avg'])} €/MWh"
    fig.text(0.02, 0.96, title, fontsize=18, weight="bold", color=TXT, va="top")
    fig.text(0.02, 0.89, sub, fontsize=12, color=TXT2, va="top")
    fig.text(0.02, 0.02, "Fonte: GME (MGP, MGP-GAS). Elaborazione: Manuel Sorrentino", fontsize=9, color=TXT2)
    fig.subplots_adjust(top=0.80, bottom=0.10, left=0.07, right=0.82)
    fig.savefig(os.path.join(out, "chart.png"))
    print(json.dumps({k: v for k, v in res.items() if k != "current"}, ensure_ascii=False))
    print(json.dumps({k: v for k, v in cur.items() if k not in ("daily", "gas_daily")}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], sys.argv[3])
