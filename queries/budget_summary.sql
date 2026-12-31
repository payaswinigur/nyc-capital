-- One row per budget line in the newest report: its budget now against the first budget on record.
WITH newest AS (SELECT MAX(period) AS period FROM project),
details AS (
    SELECT agency, fms_id, MIN(type) AS type, MIN(borough) AS borough, MIN(phase) AS phase, MIN(name) AS name
    FROM project WHERE period = (SELECT period FROM newest) GROUP BY agency, fms_id
)
SELECT b.agency, b.fms_id, d.name, d.type, d.borough, d.phase, b.first_budget, b.budget, b.spent,
       b.budget - b.first_budget         AS dollars_over,
       b.budget * 1.0 / b.first_budget - 1 AS growth
FROM budget b JOIN details d ON d.agency = b.agency AND d.fms_id = b.fms_id
WHERE b.period = (SELECT period FROM newest) AND b.first_budget > 0;
