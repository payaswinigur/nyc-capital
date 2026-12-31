-- Every time a finish date moved back since the city began publishing reasons (January 2024).
SELECT s.period, s.pid, s.agency, s.phase, s.days_moved, s.cause, s.cause_group, p.type, p.borough
FROM schedule s
LEFT JOIN (SELECT pid, period, MIN(type) AS type, MIN(borough) AS borough FROM project GROUP BY pid, period) p
       ON p.pid = s.pid AND p.period = s.period
WHERE s.days_moved > 0 AND s.period >= 202401;
