-- Q4. Zonal prices vs PUN by year (positive = zone more expensive than national price)
WITH z AS (
    SELECT d.year, p.zone_code, AVG(p.price_eur_mwh) AS avg_price
    FROM fact_price_hourly p
    JOIN dim_date d ON d.date = p.date
    GROUP BY d.year, p.zone_code
)
SELECT z.year, z.zone_code, dz.zone_name,
       ROUND(z.avg_price, 2)                AS avg_price,
       ROUND(z.avg_price - pun.avg_price, 2) AS spread_vs_pun
FROM z
JOIN z AS pun ON pun.year = z.year AND pun.zone_code = 'PUN'
JOIN dim_zone dz ON dz.zone_code = z.zone_code
WHERE z.zone_code <> 'PUN'
ORDER BY z.year, spread_vs_pun DESC;
