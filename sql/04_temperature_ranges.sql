
SELECT
    CASE
        WHEN temperature_2m < 10 THEN 'Below 10 C'
        WHEN temperature_2m < 20 THEN '10 to below 20 C'
        WHEN temperature_2m < 30 THEN '20 to below 30 C'
        ELSE '30 C and above'
    END AS temperature_range,
    COUNT(*) AS recorded_hours,
    ROUND(AVG(cnt), 2) AS average_hourly_rentals
FROM fact_bike_rentals
GROUP BY 1
ORDER BY MIN(temperature_2m);
