-- Cleaning

CREATE VIEW fixed AS
SELECT order_id, customer_id, store_id, status, gmv, discount, delivery_fee,
       promised_minutes, delivered_minutes, is_test,
       CASE WHEN lower(trim(city)) IN ('bengaluru','bangalore','blr') THEN 'Bengaluru'
            WHEN lower(trim(city)) IN ('mumbai','bombay') THEN 'Mumbai'
            WHEN lower(trim(city)) IN ('gurugram','gurgaon') THEN 'Gurugram'
            WHEN lower(trim(city)) IN ('hyderabad','hyd') THEN 'Hyderabad' END AS city,
       CAST(replace(replace(created_at, 'T', ' '), 'Z', '') AS TIMESTAMP)
         + CASE WHEN created_at LIKE '%Z' THEN INTERVAL 330 MINUTE
                ELSE INTERVAL 0 MINUTE END AS ist
FROM raw;

CREATE VIEW dedup AS
SELECT * FROM fixed
QUALIFY row_number() OVER (PARTITION BY order_id ORDER BY ist) = 1;

CREATE VIEW delivered AS
WITH refunds AS (
    SELECT regexp_replace(order_id, '-R$', '') AS order_id, SUM(-gmv) AS amount
    FROM dedup WHERE status = 'REFUNDED' AND NOT is_test
    GROUP BY 1)
SELECT o.*, COALESCE(r.amount, 0) AS refunded_gmv,
       CASE WHEN hour(o.ist) < 4 THEN 'night' ELSE 'day' END AS label,
       o.ist >= TIMESTAMP '2026-09-28' AS since_launch
FROM dedup o LEFT JOIN refunds r ON o.order_id = r.order_id
WHERE o.status = 'DELIVERED' AND NOT o.is_test;

-- Q1
SELECT COUNT(*) FROM delivered;

-- Q2
SELECT city, SUM(gmv - refunded_gmv) AS net_gmv FROM delivered
WHERE since_launch GROUP BY city ORDER BY net_gmv DESC;

-- Q3
SELECT 100.0 * COUNT(*) FILTER (WHERE label = 'night') / COUNT(*)
FROM delivered WHERE since_launch;

-- Q4
SELECT label, AVG(gmv) FROM delivered WHERE since_launch GROUP BY label;

-- Q5
SELECT label, 100.0 * AVG(CASE WHEN delivered_minutes <= promised_minutes THEN 1 ELSE 0 END)
FROM delivered WHERE since_launch GROUP BY label;

-- Q6
WITH s AS (
    SELECT d.*, 0.22 * (d.gmv - d.discount) + d.delivery_fee
           - r.rider_cost_per_order - 7.0 AS cm
    FROM delivered d JOIN rider r ON hour(d.ist) = r.hour
    WHERE d.since_launch),
n AS (SELECT date_diff('day', DATE '2026-09-28', CAST(MAX(ist) AS DATE)) + 1 AS nights FROM s)
SELECT label,
  (SUM(cm) - CASE WHEN label = 'night' THEN
     (SELECT COUNT(*) FROM stores WHERE night_enabled) * (SELECT nights FROM n) * 2300.0
   ELSE 0 END) / COUNT(*)
FROM s GROUP BY label;

-- Q7
WITH s AS (
    SELECT d.*, 0.22 * (d.gmv - d.discount) + d.delivery_fee
           - r.rider_cost_per_order - 7.0 AS cm
    FROM delivered d JOIN rider r ON hour(d.ist) = r.hour
    WHERE d.since_launch),
n AS (SELECT date_diff('day', DATE '2026-09-28', CAST(MAX(ist) AS DATE)) + 1 AS nights FROM s)
,
c AS (SELECT city, COUNT(*) AS stores_n FROM stores WHERE night_enabled GROUP BY city)
SELECT s.city, (SUM(s.cm) - COALESCE(MAX(c.stores_n), 0) * MAX(n.nights) * 2300.0) / COUNT(*) AS cm_per_order
FROM s CROSS JOIN n LEFT JOIN c ON s.city = c.city
WHERE s.label = 'night' GROUP BY s.city ORDER BY cm_per_order;

-- Q8
WITH p AS (SELECT customer_id, COUNT(*) AS k FROM delivered
  WHERE since_launch AND label = 'night' GROUP BY customer_id)
SELECT 100.0 * COUNT(*) FILTER (WHERE k >= 2) / COUNT(*) FROM p;

-- Q9
SELECT label, 100.0 * SUM(refunded_gmv) / SUM(gmv)
FROM delivered WHERE since_launch GROUP BY label;

-- Q10
SELECT COUNT(*) - COUNT(DISTINCT order_id) FROM raw;

-- Q11
SELECT COUNT(*) FROM raw WHERE created_at LIKE '%Z';

-- Q12
WITH p AS (SELECT customer_id, COUNT(*) AS k FROM delivered
  WHERE since_launch AND label = 'night' GROUP BY customer_id),
g AS (SELECT e.experiment_group, AVG(COALESCE(p.k, 0)) AS per_user
  FROM experiment e LEFT JOIN p ON e.customer_id = p.customer_id
  GROUP BY e.experiment_group)
SELECT experiment_group, per_user FROM g
UNION ALL
SELECT 'lift %', 100 * (MAX(per_user) FILTER (WHERE experiment_group = 'free_delivery')
  / MAX(per_user) FILTER (WHERE experiment_group = 'control') - 1) FROM g;
