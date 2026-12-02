-- SQLTools connection: Rahhal - Bookings (flight_portal).
SELECT current_database(), current_user;

SELECT table_schema, table_name
FROM information_schema.tables
WHERE table_schema = 'public'
ORDER BY table_name;

SELECT COUNT(*) AS booking_count FROM public.bookings;
SELECT * FROM public.bookings LIMIT 20;
