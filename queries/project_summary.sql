-- One row per project: how many times its finish date moved back, and by how much in total.
-- Projects that were already finished when the city's reports began are left out.
WITH dated AS (
    SELECT * FROM schedule WHERE finish IS NOT NULL
),
totals AS (
    SELECT pid,
           COUNT(*)                                        AS reports,
           SUM(CASE WHEN days_moved > 0 THEN 1 ELSE 0 END) AS times_late,
           MIN(period)                                     AS first_period,
           MAX(period)                                     AS last_period
    FROM dated GROUP BY pid HAVING COUNT(*) >= 2
),
details AS (  -- newest type and borough on file
    SELECT pid, type, borough,
           ROW_NUMBER() OVER (PARTITION BY pid ORDER BY period DESC) AS newest
    FROM project WHERE pid IS NOT NULL
)
SELECT t.pid, last.name, last.agency, last.phase, d.type, d.borough, t.reports, t.times_late,
       julianday(last.finish) - julianday(first.finish) AS days_late
FROM totals t
JOIN dated first ON first.pid = t.pid AND first.period = t.first_period
JOIN dated last  ON last.pid  = t.pid AND last.period  = t.last_period
LEFT JOIN details d ON d.pid = t.pid AND d.newest = 1
WHERE first.finished = 0;
