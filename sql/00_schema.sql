-- Star schema for GME day-ahead market data (2021-2025)
CREATE TABLE dim_date (
    date        TEXT PRIMARY KEY,   -- YYYY-MM-DD
    year        INTEGER, quarter INTEGER, month INTEGER, month_name TEXT,
    year_month  TEXT,
    weekday     INTEGER,            -- 1 = Monday ... 7 = Sunday
    is_weekend  INTEGER,
    period      TEXT                -- pre-crisis / crisis / post-crisis
);

CREATE TABLE dim_zone (
    zone_code TEXT PRIMARY KEY,
    zone_name TEXT,
    zone_type TEXT
);

-- MGP hourly clearing price by zone (PUN = national single price / PUN Index GME)
CREATE TABLE fact_price_hourly (
    date          TEXT REFERENCES dim_date(date),
    hour          INTEGER,           -- 1..24 (23/25 on DST days)
    zone_code     TEXT REFERENCES dim_zone(zone_code),
    price_eur_mwh REAL,
    PRIMARY KEY (date, hour, zone_code)
);

-- MGP hourly national purchases and marginal technology in the NORD zone
CREATE TABLE fact_market_hourly (
    date               TEXT REFERENCES dim_date(date),
    hour               INTEGER,
    purchases_mwh      REAL,
    marginal_tech_nord TEXT,         -- e.g. Ccgt, MC (market coupling), Idro ...
    is_peak            INTEGER,      -- Mon-Fri, hours 9-20
    PRIMARY KEY (date, hour)
);

-- MGP-GAS daily weighted average price (continuous trading) - Italian PSV day-ahead
CREATE TABLE fact_gas_daily (
    date          TEXT PRIMARY KEY REFERENCES dim_date(date),
    price_eur_mwh REAL,
    volume_mw     REAL,
    volume_mwh    REAL
);
