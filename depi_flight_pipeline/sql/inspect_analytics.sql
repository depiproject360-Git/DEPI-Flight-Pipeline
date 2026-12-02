-- SQLTools connection: Rahhal - Analytics (flight_analytics).
SELECT current_database(), current_user;

SELECT table_schema, table_name
FROM information_schema.tables
WHERE table_schema = 'analytics'
ORDER BY table_name;

SELECT COUNT(*) AS booking_count FROM analytics.fact_booking;
SELECT * FROM analytics.fact_booking LIMIT 20;
