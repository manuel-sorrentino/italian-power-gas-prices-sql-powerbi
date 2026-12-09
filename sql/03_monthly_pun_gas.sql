-- Q3. Monthly PUN vs gas: how much of the power price is explained by gas
SELECT d.year_month,
       ROUND(AVG(v.pun_base), 2)  AS pun_base,
       ROUND(AVG(v.gas_price), 2) AS gas_psv_da,
       ROUND(AVG(v.gas_price) / 0.52, 2) AS gas_fuel_cost_per_mwh_el,
       ROUND(AVG(v.spark_spread), 2) AS spark_spread
FROM v_daily v
JOIN dim_date d ON d.date = v.date
GROUP BY d.year_month
ORDER BY d.year_month;
