"""Build a SQLite database from GME historical files (MGP power 2021-2025, MGP-GAS).

Usage: python etl/build_db.py <raw_power_dir> <raw_gas_dir>
Input files: the yearly MGP xlsx files ("Anno YYYY_12.xlsx"; for 2025 the hourly
"Anno 2025_12_60.xlsx") and the MGP-GAS thermal-year files ("Annotermico*_09.xlsx")
downloaded from mercatoelettrico.org (Esiti > MGP / MGP-GAS > Statistiche > Dati storici).
"""
import sys, glob, os, sqlite3
import pandas as pd

ZONES = ["NORD", "CNOR", "CSUD", "SUD", "CALA", "SICI", "SARD"]  # Italian physical bidding zones
YEARS = range(2021, 2026)
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def power_file(raw, y):
    f = os.path.join(raw, f"Anno {y}_12_60.xlsx")
    return f if os.path.exists(f) else os.path.join(raw, f"Anno {y}_12.xlsx")


def read_sheet(path, sheet):
    df = pd.read_excel(path, sheet_name=sheet)
    df = df.rename(columns={df.columns[0]: "date", df.columns[1]: "hour"})
    df.columns = [str(c).strip() for c in df.columns]
    df["date"] = pd.to_datetime(df["date"].astype(str).str.strip(), format="%Y%m%d")
    df["hour"] = df["hour"].astype(int)
    return df


def load_power(raw):
    prices, demand, tech = [], [], []
    for y in YEARS:
        f = power_file(raw, y)
        p = read_sheet(f, "Prezzi-Prices")
        pun_col = [c for c in p.columns if c.startswith("PUN")][0]
        p = p.rename(columns={pun_col: "PUN"})
        prices.append(p.melt(id_vars=["date", "hour"], value_vars=["PUN"] + ZONES,
                             var_name="zone_code", value_name="price_eur_mwh"))
        a = read_sheet(f, "Acquisti-Purchases")
        tot = [c for c in a.columns if c.startswith("Totale")][0]
        demand.append(a[["date", "hour", tot]].rename(columns={tot: "purchases_mwh"}))
        t = read_sheet(f, "ITM-MTI")
        if "N" in t.columns:  # 2025 files list several marginal technologies per hour: keep the first
            t = t[t["N"] == 1]
        tech.append(t[["date", "hour", "NORD"]].rename(columns={"NORD": "marginal_tech_nord"}))
        print(y, os.path.basename(f), len(p), "hours")
    return pd.concat(prices), pd.concat(demand), pd.concat(tech)


def load_gas(raw):
    out = []
    for f in sorted(glob.glob(os.path.join(raw, "Annotermico*_09.xlsx"))):
        g = pd.read_excel(f, sheet_name="MGP-GAS - Negoziazione continua", header=None, skiprows=6)
        g = g.iloc[:, :4]
        g.columns = ["date", "price_eur_mwh", "volume_mw", "volume_mwh"]
        g = g.dropna(subset=["date"])
        g = g[g["date"].astype(str).str.fullmatch(r"\d{8}")]
        g["date"] = pd.to_datetime(g["date"].astype(str), format="%Y%m%d")
        out.append(g)
    g = pd.concat(out).drop_duplicates("date").sort_values("date")
    g = g[(g.date >= "2021-01-01") & (g.date <= "2025-12-31")]
    for c in ["price_eur_mwh", "volume_mw", "volume_mwh"]:
        g[c] = pd.to_numeric(g[c], errors="coerce")
    return g


def dim_date(start="2021-01-01", end="2025-12-31"):
    d = pd.DataFrame({"date": pd.date_range(start, end, freq="D")})
    d["year"] = d.date.dt.year
    d["quarter"] = d.date.dt.quarter
    d["month"] = d.date.dt.month
    d["month_name"] = d.date.dt.strftime("%b")
    d["year_month"] = d.date.dt.strftime("%Y-%m")
    d["weekday"] = d.date.dt.weekday + 1  # 1=Mon
    d["is_weekend"] = (d.weekday >= 6).astype(int)
    d["period"] = pd.cut(d.date, [pd.Timestamp("2020-12-31"), pd.Timestamp("2021-07-31"),
                                  pd.Timestamp("2022-12-31"), pd.Timestamp("2025-12-31")],
                         labels=["Pre-crisis (Jan-Jul 2021)", "Crisis (Aug 2021-Dec 2022)", "Post-crisis (2023-2025)"]).astype(str)
    return d


def main(raw_power, raw_gas):
    prices, demand, tech = load_power(raw_power)
    gas = load_gas(raw_gas)
    dd = dim_date()
    zones = pd.DataFrame({"zone_code": ["PUN"] + ZONES,
                          "zone_name": ["PUN (national)", "Nord", "Centro-Nord", "Centro-Sud", "Sud", "Calabria", "Sicilia", "Sardegna"],
                          "zone_type": ["National index"] + ["Physical zone"] * 7})
    hourly = demand.merge(tech, on=["date", "hour"], how="left")
    hourly = hourly.merge(dd[["date", "weekday"]], on="date")
    hourly["is_peak"] = ((hourly.weekday <= 5) & hourly.hour.between(9, 20)).astype(int)
    hourly = hourly.drop(columns="weekday")

    db = os.path.join(ROOT, "data", "gme.db")
    if os.path.exists(db):
        os.remove(db)
    con = sqlite3.connect(db)
    con.executescript(open(os.path.join(ROOT, "sql", "00_schema.sql")).read())
    for df in (dd, prices, hourly, gas):
        df["date"] = df["date"].dt.strftime("%Y-%m-%d")
    dd.to_sql("dim_date", con, if_exists="append", index=False)
    zones.to_sql("dim_zone", con, if_exists="append", index=False)
    prices.to_sql("fact_price_hourly", con, if_exists="append", index=False)
    hourly.to_sql("fact_market_hourly", con, if_exists="append", index=False)
    gas.to_sql("fact_gas_daily", con, if_exists="append", index=False)
    con.executescript(open(os.path.join(ROOT, "sql", "01_views.sql")).read())
    con.commit()

    out = os.path.join(ROOT, "data", "processed")
    os.makedirs(out, exist_ok=True)
    dd.to_csv(os.path.join(out, "dim_date.csv"), index=False)
    zones.to_csv(os.path.join(out, "dim_zone.csv"), index=False)
    prices.to_csv(os.path.join(out, "fact_price_hourly.csv"), index=False)
    hourly.to_csv(os.path.join(out, "fact_market_hourly.csv"), index=False)
    gas.to_csv(os.path.join(out, "fact_gas_daily.csv"), index=False)
    for t in ["dim_date", "dim_zone", "fact_price_hourly", "fact_market_hourly", "fact_gas_daily"]:
        print(t, con.execute(f"select count(*) from {t}").fetchone()[0])
    con.close()


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
