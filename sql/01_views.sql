-- Daily baseload PUN and gas, with a gas-fired generation margin
-- Spark spread (gross, no CO2): PUN - gas price / efficiency, efficiency = 52% (typical CCGT)
CREATE VIEW v_daily AS
SELECT p.date,
       AVG(p.price_eur_mwh)                                   AS pun_base,
       AVG(CASE WHEN m.is_peak = 1 THEN p.price_eur_mwh END)  AS pun_peak,
       AVG(CASE WHEN m.is_peak = 0 THEN p.price_eur_mwh END)  AS pun_offpeak,
       g.price_eur_mwh                                        AS gas_price,
       AVG(p.price_eur_mwh) - g.price_eur_mwh / 0.52          AS spark_spread
FROM fact_price_hourly p
JOIN fact_market_hourly m ON m.date = p.date AND m.hour = p.hour
LEFT JOIN fact_gas_daily g ON g.date = p.date
WHERE p.zone_code = 'PUN'
GROUP BY p.date;
