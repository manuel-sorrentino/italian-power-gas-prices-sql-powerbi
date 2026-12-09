-- Q7. Which technology sets the price in the NORD zone (share of hours per year)
SELECT d.year,
       COALESCE(m.marginal_tech_nord, 'n/a') AS technology,
       COUNT(*) AS hours,
       ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (PARTITION BY d.year), 1) AS share_pct
FROM fact_market_hourly m
JOIN dim_date d ON d.date = m.date
GROUP BY d.year, technology
ORDER BY d.year, hours DESC;
