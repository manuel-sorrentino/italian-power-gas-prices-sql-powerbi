-- Q8. The 10 most expensive days for baseload power, with the gas price that day
SELECT v.date,
       ROUND(v.pun_base, 2)  AS pun_base,
       ROUND(v.gas_price, 2) AS gas_psv_da,
       ROUND(v.spark_spread, 2) AS spark_spread
FROM v_daily v
ORDER BY v.pun_base DESC
LIMIT 10;
