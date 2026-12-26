-- Urban Pulse: SQL for the 15 analyst tasks (MySQL 8.x)
-- Database: urban_pulse_db   Table: service_requests
-- Notes:
--  * Valid resolution = closed requests with resolution_hours not empty (invalid dates already blanked).
--  * The sample is one full day (the 15th) of each month of 2025, so monthly "trend" is a snapshot per month.

-- Q1: Total distinct request volume
SELECT COUNT(DISTINCT unique_key) AS total_requests
FROM service_requests;

-- Q2: Top 10 complaint categories by count
SELECT complaint_type, COUNT(*) AS requests
FROM service_requests
GROUP BY complaint_type
ORDER BY requests DESC
LIMIT 10;

-- Q3: Agency workload distribution
SELECT agency, COUNT(*) AS requests,
       ROUND(100 * COUNT(*) / (SELECT COUNT(*) FROM service_requests), 2) AS pct_of_total
FROM service_requests
GROUP BY agency
ORDER BY requests DESC;

-- Q4: Request volume by borough
SELECT borough, COUNT(*) AS requests,
       ROUND(100 * COUNT(*) / (SELECT COUNT(*) FROM service_requests), 2) AS pct_of_total
FROM service_requests
GROUP BY borough
ORDER BY requests DESC;

-- Q5: Monthly request trend
SELECT created_year, created_month, COUNT(*) AS requests
FROM service_requests
GROUP BY created_year, created_month
ORDER BY created_year, created_month;

-- Q6: Demand by weekday and hour
SELECT created_weekday, created_hour, COUNT(*) AS requests
FROM service_requests
GROUP BY created_weekday, created_hour
ORDER BY FIELD(created_weekday,'Monday','Tuesday','Wednesday','Thursday','Friday','Saturday','Sunday'),
         created_hour;

-- Q7: Distribution of recorded request statuses
SELECT status, COUNT(*) AS requests,
       ROUND(100 * COUNT(*) / (SELECT COUNT(*) FROM service_requests), 2) AS pct_of_total
FROM service_requests
GROUP BY status
ORDER BY requests DESC;

-- Q8: Descriptive statistics for valid resolution durations (hours)
SELECT COUNT(resolution_hours)                AS valid_n,
       ROUND(AVG(resolution_hours), 2)        AS mean_hours,
       ROUND(MIN(resolution_hours), 2)        AS min_hours,
       ROUND(MAX(resolution_hours), 2)        AS max_hours,
       ROUND(STDDEV_SAMP(resolution_hours), 2) AS std_hours
FROM service_requests
WHERE resolution_hours IS NOT NULL;

-- Q8b: Median resolution duration (overall)
SELECT COUNT(*) AS valid_n, ROUND(AVG(resolution_hours), 2) AS median_hours
FROM (
    SELECT resolution_hours,
           ROW_NUMBER() OVER (ORDER BY resolution_hours) AS rn,
           COUNT(*) OVER () AS cnt
    FROM service_requests
    WHERE resolution_hours IS NOT NULL
) t
WHERE rn IN (FLOOR((cnt + 1) / 2), CEIL((cnt + 1) / 2));

-- Q9: Median resolution duration by complaint category (categories with at least 100 valid cases)
WITH ranked AS (
    SELECT complaint_type, resolution_hours,
           ROW_NUMBER() OVER (PARTITION BY complaint_type ORDER BY resolution_hours) AS rn,
           COUNT(*) OVER (PARTITION BY complaint_type) AS cnt
    FROM service_requests
    WHERE resolution_hours IS NOT NULL
)
SELECT complaint_type, MAX(cnt) AS valid_n, ROUND(AVG(resolution_hours), 2) AS median_hours
FROM ranked
WHERE rn IN (FLOOR((cnt + 1) / 2), CEIL((cnt + 1) / 2))
GROUP BY complaint_type
HAVING MAX(cnt) >= 100
ORDER BY median_hours DESC
LIMIT 15;

-- Q10: Median resolution duration by agency
WITH ranked AS (
    SELECT agency, resolution_hours,
           ROW_NUMBER() OVER (PARTITION BY agency ORDER BY resolution_hours) AS rn,
           COUNT(*) OVER (PARTITION BY agency) AS cnt
    FROM service_requests
    WHERE resolution_hours IS NOT NULL
)
SELECT agency, MAX(cnt) AS valid_n, ROUND(AVG(resolution_hours), 2) AS median_hours
FROM ranked
WHERE rn IN (FLOOR((cnt + 1) / 2), CEIL((cnt + 1) / 2))
GROUP BY agency
HAVING MAX(cnt) >= 100
ORDER BY median_hours DESC;

-- Q11: IQR-based outlier investigation (quartiles by nearest rank, so they can differ slightly from pandas)
WITH ranked AS (
    SELECT resolution_hours,
           ROW_NUMBER() OVER (ORDER BY resolution_hours) AS rn,
           COUNT(*) OVER () AS cnt
    FROM service_requests
    WHERE resolution_hours IS NOT NULL
),
q AS (
    SELECT MAX(CASE WHEN rn = CEIL(0.25 * cnt) THEN resolution_hours END) AS q1,
           MAX(CASE WHEN rn = CEIL(0.75 * cnt) THEN resolution_hours END) AS q3,
           MAX(cnt) AS n
    FROM ranked
)
SELECT q.n AS valid_n,
       ROUND(q.q1, 2) AS q1,
       ROUND(q.q3, 2) AS q3,
       ROUND(q.q3 - q.q1, 2) AS iqr,
       ROUND(q.q3 + 1.5 * (q.q3 - q.q1), 2) AS upper_fence,
       (SELECT COUNT(*) FROM service_requests s
         WHERE s.resolution_hours > q.q3 + 1.5 * (q.q3 - q.q1)) AS outliers
FROM q;

-- Q11b: Which complaint types contain the most outliers (fence 177.56 hrs from the Python EDA)
SELECT complaint_type, COUNT(*) AS outlier_requests
FROM service_requests
WHERE resolution_hours > 177.56
GROUP BY complaint_type
ORDER BY outlier_requests DESC
LIMIT 10;

-- Q12: Resolution-time distribution (buckets)
SELECT CASE
         WHEN resolution_hours < 1   THEN '1) under 1 hour'
         WHEN resolution_hours < 24  THEN '2) 1 to 24 hours'
         WHEN resolution_hours < 72  THEN '3) 1 to 3 days'
         WHEN resolution_hours < 168 THEN '4) 3 to 7 days'
         WHEN resolution_hours < 720 THEN '5) 7 to 30 days'
         ELSE '6) over 30 days'
       END AS duration_bucket,
       COUNT(*) AS requests
FROM service_requests
WHERE resolution_hours IS NOT NULL
GROUP BY duration_bucket
ORDER BY duration_bucket;

-- Q12b: Skewness of resolution hours (population formula)
SELECT ROUND(AVG(POW(s.resolution_hours - m.mean_h, 3)) / POW(m.sd_h, 3), 2) AS skewness
FROM service_requests s,
     (SELECT AVG(resolution_hours) AS mean_h, STDDEV_POP(resolution_hours) AS sd_h
      FROM service_requests WHERE resolution_hours IS NOT NULL) m
WHERE s.resolution_hours IS NOT NULL;

-- Q13: Geographic concentration - top 10 location grid cells (coordinates rounded to 2 decimals)
SELECT ROUND(latitude, 2) AS lat_cell, ROUND(longitude, 2) AS lon_cell, COUNT(*) AS requests
FROM service_requests
WHERE latitude IS NOT NULL AND longitude IS NOT NULL AND invalid_coords = 0
GROUP BY lat_cell, lon_cell
ORDER BY requests DESC
LIMIT 10;

-- Q13b: Borough summary with share of usable coordinates
SELECT borough, COUNT(*) AS requests,
       SUM(latitude IS NOT NULL AND longitude IS NOT NULL) AS with_coordinates,
       ROUND(100 * SUM(latitude IS NOT NULL AND longitude IS NOT NULL) / COUNT(*), 2) AS pct_with_coordinates
FROM service_requests
GROUP BY borough
ORDER BY requests DESC;

-- Q14: Recorded closure-rate comparison by borough
SELECT borough, COUNT(*) AS requests, SUM(is_closed) AS closed,
       ROUND(100 * AVG(is_closed), 2) AS closure_rate_pct
FROM service_requests
GROUP BY borough
ORDER BY closure_rate_pct DESC;

-- Q14b: Recorded closure-rate comparison by agency (agencies with at least 100 requests)
SELECT agency, COUNT(*) AS requests, SUM(is_closed) AS closed,
       ROUND(100 * AVG(is_closed), 2) AS closure_rate_pct
FROM service_requests
GROUP BY agency
HAVING COUNT(*) >= 100
ORDER BY closure_rate_pct DESC;

-- Q15: Categories with both high request volume and long median resolution (at least 500 valid cases)
WITH ranked AS (
    SELECT complaint_type, resolution_hours,
           ROW_NUMBER() OVER (PARTITION BY complaint_type ORDER BY resolution_hours) AS rn,
           COUNT(*) OVER (PARTITION BY complaint_type) AS cnt
    FROM service_requests
    WHERE resolution_hours IS NOT NULL
)
SELECT complaint_type, MAX(cnt) AS valid_n, ROUND(AVG(resolution_hours), 2) AS median_hours
FROM ranked
WHERE rn IN (FLOOR((cnt + 1) / 2), CEIL((cnt + 1) / 2))
GROUP BY complaint_type
HAVING MAX(cnt) >= 500
ORDER BY median_hours DESC
LIMIT 10;
