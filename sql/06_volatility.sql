-- Q6. Monthly realised volatility of daily log-returns (annualised, 365 days)
WITH r AS (
    SELECT date,
           LN(pun_base  / LAG(pun_base)  OVER (ORDER BY date)) AS r_pun,
           LN(gas_price / LAG(gas_price) OVER (ORDER BY date)) AS r_gas
    FROM v_daily
)
SELECT d.year_month,
       ROUND(SQRT(AVG(r_pun * r_pun) - AVG(r_pun) * AVG(r_pun)) * SQRT(365) * 100, 1) AS vol_pun_pct,
       ROUND(SQRT(AVG(r_gas * r_gas) - AVG(r_gas) * AVG(r_gas)) * SQRT(365) * 100, 1) AS vol_gas_pct
FROM r
JOIN dim_date d ON d.date = r.date
WHERE r_pun IS NOT NULL
GROUP BY d.year_month
ORDER BY d.year_month;
