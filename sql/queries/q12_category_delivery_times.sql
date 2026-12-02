-- ============================================================================
-- Q12 | Which product categories take longest to deliver
-- Business question : Which product categories have the longest delivery times?
-- Why it matters   : Bulky or remote-supplier categories set customer
--                    expectations. If slow categories are also large revenue
--                    categories, the fix is logistics; if they are small, the
--                    fix may be to stop promising fast delivery on them.
-- Techniques       : join at item grain (v_order_items), GROUP BY + HAVING to
--                    drop statistically thin categories, COUNT(DISTINCT) to
--                    avoid double counting multi-item orders, RANK() for the
--                    speed league table, conditional aggregation for late rate.
-- Definitions      : delivery_days = purchase -> delivered to customer;
--                    late_pct is computed on distinct orders, not item rows,
--                    because one late order with three items is still one late
--                    order.
-- Output           : 15 slowest categories with >= 100 delivered orders.
-- ============================================================================

WITH category_delivery AS (
    SELECT category,
           COUNT(DISTINCT order_id)                                   AS delivered_orders,
           COUNT(*)                                                   AS items,
           ROUND(AVG(delivery_days), 1)                               AS avg_delivery_days,
           ROUND(AVG(promised_days), 1)                               AS avg_promised_days,
           ROUND(AVG(delay_days), 1)                                  AS avg_vs_promise_days,
           COUNT(DISTINCT CASE WHEN is_late = 1 THEN order_id END)     AS late_orders,
           ROUND(100.0 * COUNT(DISTINCT CASE WHEN is_late = 1 THEN order_id END)
                 / COUNT(DISTINCT order_id), 2)                       AS late_pct
    FROM v_order_items
    WHERE is_delivered = 1
      AND purchase_ts >= '2017-01-01'
      AND purchase_ts <  '2018-09-01'
    GROUP BY category
    HAVING COUNT(DISTINCT order_id) >= 100
)
SELECT RANK() OVER (ORDER BY avg_delivery_days DESC) AS slowest_rank,
       category,
       delivered_orders,
       items,
       avg_delivery_days,
       avg_promised_days,
       avg_vs_promise_days,
       late_orders,
       late_pct
FROM category_delivery
ORDER BY slowest_rank, category
LIMIT 15;
