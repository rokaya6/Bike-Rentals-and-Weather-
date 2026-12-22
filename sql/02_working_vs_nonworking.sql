
SELECT
    CASE
        WHEN d.workingday = 1 THEN 'Working day'
        ELSE 'Non-working day'
    END AS day_type,
    COUNT(*) AS recorded_hours,
    ROUND(AVG(f.cnt), 2) AS average_hourly_rentals
FROM fact_bike_rentals AS f
JOIN dim_date AS d
    ON f.date_key = d.date_key
GROUP BY d.workingday
ORDER BY d.workingday DESC;
