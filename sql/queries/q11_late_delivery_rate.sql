-- ============================================================================
-- Q11 | Percentage of orders delivered late
-- Business question : What percentage of orders are delivered late?
-- Why it matters   : The estimate shown at checkout is a public promise. Late
--                    delivery is the single strongest driver of bad reviews
--                    (see Q14) and of support cost, so it belongs in the
--                    operational scorecard.
-- Techniques       : conditional aggregation with CASE WHEN, CTE with
--                    UNION ALL to report one overall row plus a per-year
--                    breakdown in a single result set, date comparison between
--                    actual and estimated delivery timestamps.
-- Definitions      : late = delivered_customer_ts > estimated_delivery_ts.
--                    Only delivered orders are in scope (open, cancelled and
--                    unavailable orders have no delivery event).
--                    avg_vs_promise_days is negative when delivery beat the
--                    estimate, so it shows how much buffer the promise carries.
-- Output           : overall + per purchase year.
-- ============================================================================

WITH delivered AS (
    SELECT purchase_year,
           is_late,
           delay_days,
           delivery_days,
           promised_days
    FROM v_orders
    WHERE in_window = 1
      AND is_delivered = 1
),
overall AS (
    SELECT '1. all delivered orders' AS segment,
           COUNT(*)                                                        AS delivered_orders,
           SUM(is_late)                                                    AS late_orders,
           ROUND(100.0 * SUM(is_late) / COUNT(*), 2)                       AS late_pct,
           ROUND(AVG(delay_days), 1)                                       AS avg_vs_promise_days,
           ROUND(AVG(CASE WHEN is_late = 1 THEN delay_days END), 1)        AS avg_days_late,
           ROUND(AVG(delivery_days), 1)                                    AS avg_delivery_days,
           ROUND(AVG(promised_days), 1)                                    AS avg_promised_days
    FROM delivered
),
by_year AS (
    SELECT '2. purchased in ' || purchase_year AS segment,
           COUNT(*)                                                        AS delivered_orders,
           SUM(is_late)                                                    AS late_orders,
           ROUND(100.0 * SUM(is_late) / COUNT(*), 2)                       AS late_pct,
           ROUND(AVG(delay_days), 1)                                       AS avg_vs_promise_days,
           ROUND(AVG(CASE WHEN is_late = 1 THEN delay_days END), 1)        AS avg_days_late,
           ROUND(AVG(delivery_days), 1)                                    AS avg_delivery_days,
           ROUND(AVG(promised_days), 1)                                    AS avg_promised_days
    FROM delivered
    GROUP BY purchase_year
)
SELECT segment,
       delivered_orders,
       late_orders,
       late_pct,
       avg_delivery_days,
       avg_promised_days,
       avg_vs_promise_days,
       avg_days_late
FROM (SELECT * FROM overall UNION ALL SELECT * FROM by_year)
ORDER BY segment;
