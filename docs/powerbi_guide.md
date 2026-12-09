# Power BI dashboard — build guide

The dashboard has three pages on top of the star schema produced by `etl/build_db.py`.

## 1. Load the data

1. **Get Data › Text/CSV.** Load the five files in `data/processed/`:
   - `dim_date`
   - `dim_zone`
   - `fact_price_hourly`
   - `fact_market_hourly`
   - `fact_gas_daily`
2. **Transform Data (Power Query).** The CSVs use a dot as the decimal separator. On an Italian-locale PC, set every numeric column via *Change Type › Using Locale… › Decimal Number, English (United States)*. Otherwise 125.46 becomes 12546.
3. **Types.** Set `date` to *Date* in every table. Set `hour`, `year`, `month` and `weekday` to *Whole Number*.
4. **Close & Apply.**

## 2. Model

- **Mark as date table.** Select `dim_date`, then *Table tools › Mark as date table › date*.
- **Relationships.** All are single-direction, one-to-many:
  - `dim_date[date]` 1 → * `fact_price_hourly[date]`
  - `dim_date[date]` 1 → * `fact_market_hourly[date]`
  - `dim_date[date]` 1 → * `fact_gas_daily[date]`
  - `dim_zone[zone_code]` 1 → * `fact_price_hourly[zone_code]`
- **Calculated column** in `fact_price_hourly`:

```DAX
Is Peak =
VAR wd = RELATED ( dim_date[weekday] )
RETURN IF ( wd <= 5 && fact_price_hourly[hour] >= 9 && fact_price_hourly[hour] <= 20, 1, 0 )
```

- **Sort order.** Sort `dim_date[month_name]` by `dim_date[month]`.

## 3. Measures

Put all measures in a dedicated table: *Enter Data*, an empty table named `_Measures`.

```DAX
Avg Price = AVERAGE ( fact_price_hourly[price_eur_mwh] )

PUN = CALCULATE ( [Avg Price], dim_zone[zone_code] = "PUN" )

PUN Peak = CALCULATE ( [PUN], fact_price_hourly[Is Peak] = 1 )

PUN Off-peak = CALCULATE ( [PUN], fact_price_hourly[Is Peak] = 0 )

Peak Premium % = DIVIDE ( [PUN Peak], [PUN Off-peak] ) - 1

Gas Price = AVERAGE ( fact_gas_daily[price_eur_mwh] )

Gas Fuel Cost = [Gas Price] / 0.52

Spark Spread = [PUN] - [Gas Fuel Cost]

Spread vs PUN = [Avg Price] - CALCULATE ( [Avg Price], REMOVEFILTERS ( dim_zone ), dim_zone[zone_code] = "PUN" )

Hours >= 300 =
CALCULATE (
    COUNTROWS ( fact_price_hourly ),
    dim_zone[zone_code] = "PUN",
    fact_price_hourly[price_eur_mwh] >= 300
)

Shape Index = DIVIDE ( [PUN], CALCULATE ( [PUN], REMOVEFILTERS ( fact_price_hourly[hour] ) ) )

CCGT Share % =
DIVIDE (
    CALCULATE ( COUNTROWS ( fact_market_hourly ), fact_market_hourly[marginal_tech_nord] = "Ccgt" ),
    COUNTROWS ( fact_market_hourly )
)

PUN YoY % =
VAR prev = CALCULATE ( [PUN], SAMEPERIODLASTYEAR ( dim_date[date] ) )
RETURN DIVIDE ( [PUN] - prev, prev )
```

### Check the measures

With a year slicer, the cards must show these values:

| Year | PUN | Gas Price | Spark Spread |
|---|---|---|---|
| 2021 | 125.46 | 46.30 | ≈ 36.4 |
| 2022 | 303.95 | 123.81 | ≈ 65.9 |
| 2023 | 127.24 | 42.11 | ≈ 46.3 |
| 2024 | 108.52 | 36.35 | ≈ 38.6 |
| 2025 | 115.94 | 38.59 | ≈ 41.7 |

If PUN reads 12,546, the decimal locale was not set in step 1.

The spark spread can differ from `results/02_annual_summary.csv` in the second decimal. The CSV averages daily values, while the measure averages hourly values.

## 4. Pages

### Page 1 — Overview

- **Slicer:** `dim_date[year]`, shown as tiles.
- **KPI cards:**
  - PUN
  - Gas Price
  - Spark Spread
  - Peak Premium %
  - PUN YoY %
- **Line chart:**
  - X axis: `dim_date[year_month]`
  - Values: PUN, Gas Fuel Cost
  - The finding to show: power tracks the fuel cost of gas.
- **Stacked column chart:** CCGT Share % by year.

### Page 2 — The 2021–2022 crisis

- **Slicer:** `dim_date[period]`.
- **Clustered column chart:** PUN by period.
- **Card:** Hours >= 300.
- **Table:** the most expensive days.
  - Columns: `dim_date[date]`, PUN, Gas Price, Spark Spread.
  - Use a Top N filter (10) on PUN.

### Page 3 — Zones and hours

- **Matrix:** rows `dim_zone[zone_name]`, columns `dim_date[year]`, value Spread vs PUN.
  - Conditional formatting: a diverging background with the centre at 0.
  - Exclude PUN with a filter on `zone_code`.
- **Line chart:** X axis `fact_price_hourly[hour]`, value Shape Index, legend `dim_date[year]`. This chart shows the midday solar dip.
- **Stacked 100% column chart:** X axis `dim_date[year]`, legend `fact_market_hourly[marginal_tech_nord]`, value Count of rows.

## 5. Publish

1. Save the file as `GME_Energy_Prices.pbix`.
2. Export each page as an image (*File › Export › PDF*, or a screenshot).
3. Add the images to `docs/img/` and the README.
4. If you have a Power BI service account, *Publish to web* gives a public link for the portfolio. Only do this with aggregated data.
