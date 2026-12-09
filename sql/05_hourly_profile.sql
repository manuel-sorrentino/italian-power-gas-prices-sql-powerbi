-- Q5. Average PUN by hour of day and year: the solar "duck curve" deepening over time
SELECT d.year, p.hour,
       ROUND(AVG(p.price_eur_mwh), 2) AS avg_pun,
       ROUND(AVG(p.price_eur_mwh) / AVG(AVG(p.price_eur_mwh)) OVER (PARTITION BY d.year), 3) AS shape_index
FROM fact_price_hourly p
JOIN dim_date d ON d.date = p.date
WHERE p.zone_code = 'PUN' AND p.hour <= 24
GROUP BY d.year, p.hour
ORDER BY d.year, p.hour;
