-- ============================================================================
-- Q07 | Repeat purchase rate
-- Business question : What percentage of customers make repeat purchases?
-- Why it matters   : Retention is the cheapest growth lever in e-commerce. The
--                    repeat rate also explains how much revenue depends on
--                    returning customers rather than constant acquisition.
-- Techniques       : CTE, conditional aggregation (CASE WHEN), HAVING,
--                    correlated subquery to find each customer's SECOND order,
--                    date arithmetic for the 90-day repurchase window.
-- Definitions      : repeat customer = >= 2 distinct valid orders in the
--                    analysis window (customer_unique_id grain).
--                    repeat_within_90d = second order placed <= 90 days after
--                    the first. Revenue share is measured on valid revenue.
-- Output           : a single KPI row.
-- ============================================================================

WITH per_customer AS (
    SELECT customer_unique_id,
           COUNT(*)              AS n_orders,
           MIN(purchase_ts)      AS first_order_ts,
           SUM(order_total)      AS revenue
    FROM v_orders
    WHERE in_window = 1
      AND is_valid_sale = 1
    GROUP BY customer_unique_id
),
flagged AS (
    SELECT p.customer_unique_id,
           p.n_orders,
           p.first_order_ts,
           p.revenue,
           CASE WHEN p.n_orders > 1 THEN 1 ELSE 0 END AS is_repeat,
           -- correlated subquery: the earliest later order for THIS customer
           (SELECT MIN(o.purchase_ts)
              FROM v_orders o
             WHERE o.customer_unique_id = p.customer_unique_id
               AND o.in_window = 1
               AND o.is_valid_sale = 1
               AND o.purchase_ts > p.first_order_ts) AS second_order_ts
    FROM per_customer p
)
SELECT COUNT(*)                                                     AS customers,
       SUM(is_repeat)                                               AS repeat_customers,
       ROUND(100.0 * SUM(is_repeat) / COUNT(*), 2)                  AS repeat_rate_pct,
       COUNT(*) - SUM(is_repeat)                                    AS one_time_customers,
       ROUND(100.0 * (COUNT(*) - SUM(is_repeat)) / COUNT(*), 2)     AS one_time_rate_pct,
       SUM(CASE WHEN second_order_ts IS NOT NULL
                     AND julianday(second_order_ts) - julianday(first_order_ts) <= 90
                THEN 1 ELSE 0 END)                                  AS repeat_within_90_days,
       ROUND(100.0 * SUM(CASE WHEN second_order_ts IS NOT NULL
                                   AND julianday(second_order_ts) - julianday(first_order_ts) <= 90
                              THEN 1 ELSE 0 END) / COUNT(*), 2)     AS repeat_within_90d_pct,
       ROUND(100.0 * SUM(CASE WHEN is_repeat = 1 THEN revenue ELSE 0 END)
             / SUM(revenue), 2)                                     AS revenue_from_repeat_pct,
       ROUND(AVG(CASE WHEN is_repeat = 1 THEN revenue END), 2)      AS avg_revenue_per_repeat_customer,
       ROUND(AVG(CASE WHEN is_repeat = 0 THEN revenue END), 2)      AS avg_revenue_per_one_time_customer
FROM flagged;
