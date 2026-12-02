-- ============================================================================
-- Q04 | Average order value (AOV)
-- Business question : What is the average order value, and what shapes it?
-- Why it matters    : AOV is the lever behind every revenue-per-visit decision
--                     (bundles, free-shipping thresholds, cross-sell). Reporting
--                     the median next to the mean shows whether a handful of
--                     large orders is distorting the average.
-- Techniques        : order-grain CTE (one row per order, so multi-item orders
--                     are not over-weighted), window aggregates (SUM/AVG over
--                     the whole partition), a median via ROW_NUMBER(), and a
--                     comparison of order value against payment value.
-- Definitions       : AOV = total revenue / valid orders, where total revenue
--                     includes freight. The median uses every order's value.
-- Output            : a single KPI row.
-- ============================================================================

WITH order_level AS (
    SELECT order_id,
           order_total,
           item_revenue,
           freight_revenue,
           n_items,
           COALESCE(payment_total, order_total) - order_total AS payment_minus_order
    FROM v_orders
    WHERE in_window = 1
      AND is_valid_sale = 1
),
stats AS (
    SELECT order_total,
           n_items,
           payment_minus_order,
           ROW_NUMBER() OVER (ORDER BY order_total) AS rn,
           COUNT(*)    OVER ()                      AS n,
           SUM(order_total) OVER ()                 AS revenue,
           AVG(order_total) OVER ()                 AS aov,
           SUM(freight_revenue) OVER ()             AS freight,
           SUM(CASE WHEN n_items = 1 THEN 1 ELSE 0 END) OVER () AS single_item_orders
    FROM order_level
)
SELECT COUNT(*)                                                          AS orders,
       ROUND(MAX(revenue), 2)                                            AS total_revenue,
       ROUND(MAX(aov), 2)                                                AS avg_order_value,
       ROUND(AVG(CASE WHEN rn IN ((n + 1) / 2, (n + 2) / 2)
                      THEN order_total END), 2)                          AS median_order_value,
       ROUND(AVG(n_items), 2)                                            AS avg_items_per_order,
       ROUND(100.0 * MAX(single_item_orders) / COUNT(*), 1)              AS pct_single_item_orders,
       ROUND(100.0 * MAX(freight) / MAX(revenue), 1)                     AS freight_pct_of_revenue,
       ROUND(AVG(payment_minus_order), 2)                                AS avg_payment_minus_order
FROM stats;
