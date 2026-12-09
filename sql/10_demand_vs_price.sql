-- Q10. Price by national demand decile (MGP purchases), per year
WITH x AS (
    SELECT d.year, m.purchases_mwh, p.price_eur_mwh,
           NTILE(10) OVER (PARTITION BY d.year ORDER BY m.purchases_mwh) AS demand_decile
    FROM fact_market_hourly m
    JOIN fact_price_hourly p ON p.date = m.date AND p.hour = m.hour AND p.zone_code = 'PUN'
    JOIN dim_date d ON d.date = m.date
)
SELECT year, demand_decile,
       ROUND(AVG(purchases_mwh), 0) AS avg_purchases_mwh,
       ROUND(AVG(price_eur_mwh), 2) AS avg_pun
FROM x
GROUP BY year, demand_decile
ORDER BY year, demand_decile;
