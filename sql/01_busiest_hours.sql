
SELECT
    h.hour_key AS hour,
    ROUND(AVG(f.cnt), 2) AS average_rentals
FROM fact_bike_rentals AS f
JOIN dim_hour AS h
    ON f.hour_key = h.hour_key
GROUP BY h.hour_key
ORDER BY average_rentals DESC
LIMIT 5;
