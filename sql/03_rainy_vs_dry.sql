
SELECT
    CASE
        WHEN precipitation > 0 THEN 'Wet'
        ELSE 'Dry'
    END AS weather_condition,
    COUNT(*) AS recorded_hours,
    ROUND(AVG(cnt), 2) AS average_hourly_rentals
FROM fact_bike_rentals
GROUP BY
    CASE
        WHEN precipitation > 0 THEN 'Wet'
        ELSE 'Dry'
    END
ORDER BY weather_condition;
