-- Q2. Annual summary: baseload, peak and off-peak PUN, gas, gross spark spread
SELECT d.year,
       ROUND(AVG(v.pun_base), 2)     AS pun_base,
       ROUND(AVG(v.pun_peak), 2)     AS pun_peak,
       ROUND(AVG(v.pun_offpeak), 2)  AS pun_offpeak,
       ROUND(AVG(v.gas_price), 2)    AS gas_psv_da,
       ROUND(AVG(v.spark_spread), 2) AS spark_spread,
       ROUND(AVG(v.pun_base) / AVG(v.gas_price), 2) AS implied_heat_rate
FROM v_daily v
JOIN dim_date d ON d.date = v.date
GROUP BY d.year
ORDER BY d.year;
