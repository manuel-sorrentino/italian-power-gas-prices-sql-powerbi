# Italian Power & Gas Prices 2021–2025 — SQL + Power BI

An end-to-end analysis of the Italian day-ahead electricity market (MGP) and the Italian gas day-ahead market (MGP-GAS, PSV) from 2021 to 2025, built on the public historical data of GME (Gestore dei Mercati Energetici).

The project covers the full cycle: an **ETL in Python**, a **star-schema SQLite database**, **10 SQL analysis queries** (CTEs, window functions, NTILE, LAG) and a **3-page Power BI dashboard** built on the same model.

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.25045136.svg)](https://doi.org/10.5281/zenodo.25045136)

**▶ Live dashboard:** [interactive web version](https://manuel-sorrentino.github.io/manuel-sorrentino-portfolio/dashboard-prezzi-energia.html) (monthly data from January 2021, no install needed)

**Author:** Manuel Sorrentino — [Portfolio](https://manuel-sorrentino.github.io/manuel-sorrentino-portfolio/) · [ORCID](https://orcid.org/0009-0000-1854-9913)

---

## Key findings

| Year | PUN baseload €/MWh | Peak | Off-peak | Gas (PSV DA) €/MWh | Gross spark spread* |
|---|---|---|---|---|---|
| 2021 | 125.5 | 140.9 | 118.2 | 46.3 | 36.4 |
| 2022 | 304.0 | 335.6 | 290.8 | 123.8 | 65.9 |
| 2023 | 127.2 | 137.1 | 123.2 | 42.1 | 46.3 |
| 2024 | 108.5 | 115.9 | 105.7 | 36.4 | 38.6 |
| 2025 | 115.9 | 121.1 | 115.2 | 38.6 | 41.7 |

\*PUN baseload minus gas price / 0.52 (typical CCGT efficiency), before CO₂ costs.

1. **Power follows gas.** The correlation between monthly PUN and the PSV gas price is 0.996 (0.98 on daily data). Gas-fired plants (CCGT) set the price in the NORD zone in 49–61% of hours every year.
2. **The 2022 crisis in numbers.** Between August 2021 and December 2022 the average hourly PUN was 273 €/MWh, against 72 €/MWh in January–July 2021. In that period, 3,819 hours cleared above 300 €/MWh. The ten most expensive days were all between 23 August and 1 September 2022, when baseload peaked at 740 €/MWh (29 Aug 2022).
3. **Solar is reshaping the daily curve.** At 14:00 the price was 94% of the yearly average in 2021; in 2025 it was 77%. The evening peak (20:00) rose from 121% to 127%. As a result, the peak/off-peak premium shrank from +19% (2021) to +5% (2025).
4. **Zonal spreads matter in stress.** In 2022 the NORD zone traded 3.9 €/MWh above the PUN and Sardinia 17.0 €/MWh below it. In 2024 Sicily was the most expensive zone (+3.7 €/MWh).

![PUN vs gas](docs/img/01_pun_vs_gas.png)
![Hourly shape](docs/img/02_hourly_shape.png)
![Marginal technology](docs/img/03_marginal_technology.png)

---

## Data model

```
dim_date ──┬──< fact_price_hourly >── dim_zone
           ├──< fact_market_hourly
           └──< fact_gas_daily
```

| Table | Grain | Rows | Content |
|---|---|---|---|
| `dim_date` | day | 1,826 | calendar, weekend flag, period (pre-crisis / crisis / post-crisis) |
| `dim_zone` | zone | 8 | PUN + 7 Italian physical bidding zones |
| `fact_price_hourly` | day × hour × zone | 350,592 | MGP clearing price, €/MWh |
| `fact_market_hourly` | day × hour | 43,824 | national purchases (MWh), marginal technology in NORD, peak flag |
| `fact_gas_daily` | gas day | 1,826 | MGP-GAS weighted average price and volumes |

`v_daily` (view) aggregates to daily baseload, peak and off-peak PUN, the gas price and the gross spark spread.

## SQL analyses (`sql/`)

| File | Question | Techniques |
|---|---|---|
| `02_annual_summary.sql` | Yearly baseload / peak / off-peak, gas, spark spread | view, conditional aggregation |
| `03_monthly_pun_gas.sql` | How much of the power price is gas fuel cost? | GROUP BY, derived metrics |
| `04_zonal_spread.sql` | Which zones trade above/below the PUN? | CTE, self-join |
| `05_hourly_profile.sql` | How has the daily shape changed? | window AVG OVER PARTITION |
| `06_volatility.sql` | Monthly realised volatility of power and gas | LAG, LN, SQRT |
| `07_marginal_technology.sql` | Which technology sets the price? | window share of total |
| `08_top_days.sql` | The 10 most expensive days | ORDER BY / LIMIT |
| `09_period_comparison.sql` | Pre-crisis vs crisis vs post-crisis | CTE, dispersion, threshold counts |
| `10_demand_vs_price.sql` | Does price rise with demand? | NTILE deciles |

Query outputs are saved in `results/`.

## Power BI dashboard

The dashboard has three pages on the same star schema. It is built as a Power BI project (PBIP), so the semantic model is plain text and versioned here: see [`powerbi/GME_Energy_Prices.SemanticModel/definition`](powerbi/GME_Energy_Prices.SemanticModel/definition).

- **Tables:** the five tables are loaded with Power Query M from `data/processed/`. The `DataFolder` parameter points to that folder.
- **Relationships:** four one-to-many relationships; `dim_date` is marked as the date table.
- **Measures:** 14 DAX measures in `_Measures`. They cover PUN, peak and off-peak prices, the peak premium, the gas fuel cost, the spark spread, the zonal spread vs PUN, hours above 300 €/MWh, the hourly shape index, the CCGT share and the year-on-year change.
- **Columns added in the model:** a calculated column `Is Peak` (DAX), and the M columns `period_order` and `tech_group`.

**1 · Overview:** KPI cards with a year slicer, monthly PUN vs gas fuel cost, and the CCGT share by year.
![Overview](docs/img/powerbi_1_overview.jpg)

**2 · The 2021–2022 crisis:** prices by period, daily PUN vs gas, and the days above 600 €/MWh.
![Crisis](docs/img/powerbi_2_crisis.jpg)

**3 · Zones, hours and price-setting technology:** the zonal spread matrix, the hourly shape by year, and the marginal technology mix.
![Zones and hours](docs/img/powerbi_3_zones_hours.jpg)

[`docs/powerbi_guide.md`](docs/powerbi_guide.md) explains how to rebuild the model step by step.

## Reproduce

1. Download from [mercatoelettrico.org](https://www.mercatoelettrico.org):
   - *Esiti › Elettricità › MGP › Statistiche › Dati storici*: the years 2021–2025;
   - *Esiti › Gas › MGP-GAS › Statistiche › Dati storici*: the thermal years 2020/21–2025/26.
2. Unzip the power files into `raw/power/` and the gas files into `raw/gas/`.
3. Run:

```bash
pip install pandas openpyxl matplotlib
python etl/build_db.py raw/power raw/gas   # builds data/gme.db and data/processed/*.csv
python etl/run_queries.py                  # writes results/*.csv
python etl/make_charts.py                  # writes docs/img/*.png
```

Then open the Power BI project, set the `DataFolder` parameter to your `data/processed/` folder and refresh.

## Notes and limits

- **Price index.** From 2025 the national price is the *PUN Index GME*. Since 1 October 2025 MGP clears at 15-minute granularity; this project uses GME's hourly ex-post re-elaboration for October–December 2025.
- **Spark spread.** It is *gross*: it excludes CO₂ (EUA) costs and the variable cost of the plant, so it overstates the real margin.
- **Gas price.** The gas series is the MGP-GAS continuous-trading weighted average, a day-ahead PSV proxy.
- **Volatility.** Daily-return volatility of power (about 220% annualised) is driven largely by the weekday/weekend pattern. It is a descriptive measure, not a risk model. For risk modelling, see my [thesis work on VaR](https://manuel-sorrentino.github.io/manuel-sorrentino-portfolio/value-at-risk.html).
- **Licence of the data.** Data © GME S.p.A., used under the terms of use of mercatoelettrico.org. Neither the raw files nor the hourly tables are redistributed here: only aggregated results are.
