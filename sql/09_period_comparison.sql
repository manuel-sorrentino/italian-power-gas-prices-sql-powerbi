-- Q9. Pre-crisis vs crisis vs post-crisis: level, dispersion and extreme hours
WITH h AS (
    SELECT d.period, p.date, p.price_eur_mwh
    FROM fact_price_hourly p
    JOIN dim_date d ON d.date = p.date
    WHERE p.zone_code = 'PUN'
)
SELECT period,
       COUNT(*)                                            AS hours,
       ROUND(AVG(price_eur_mwh), 2)                        AS avg_pun,
       ROUND(SQRT(AVG(price_eur_mwh * price_eur_mwh) - AVG(price_eur_mwh) * AVG(price_eur_mwh)), 2) AS std_pun,
       ROUND(MAX(price_eur_mwh), 2)                        AS max_pun,
       SUM(price_eur_mwh >= 300)                           AS hours_above_300,
       SUM(price_eur_mwh <= 5)                             AS hours_at_or_below_5
FROM h
GROUP BY period
ORDER BY MIN(date);
