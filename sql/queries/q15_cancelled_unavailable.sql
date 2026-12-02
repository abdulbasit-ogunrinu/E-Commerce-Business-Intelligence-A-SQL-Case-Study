-- ============================================================================
-- Q15 | Share of orders cancelled or unavailable
-- Business question : What percentage of orders are cancelled or unavailable?
-- Why it matters   : Leakage before revenue is realised. Cancellations and
--                    unavailable items cost acquisition, support and trust, and
--                    they must be excluded from revenue or the headline number
--                    is overstated. This query quantifies the size of that
--                    adjustment and the revenue it removes.
-- Techniques       : GROUP BY on a categorical column, window SUM() for share of
--                    total, conditional aggregation for the combined row,
--                    CASE WHEN to state the revenue treatment explicitly,
--                    UNION ALL to append a combined KPI row.
-- Definitions      : revenue_treatment = 'excluded' for canceled/unavailable,
--                    'included' for everything else (orders that were invoiced,
--                    shipped or delivered).
-- Output           : one row per status plus a combined canceled+unavailable row.
-- ============================================================================

WITH status_counts AS (
    SELECT order_status,
           COUNT(*)                    AS orders,
           ROUND(SUM(item_revenue), 2)    AS item_revenue,
           ROUND(SUM(freight_revenue), 2) AS freight_revenue,
           ROUND(SUM(order_total), 2)     AS total_revenue
    FROM v_orders
    WHERE in_window = 1
    GROUP BY order_status
),
with_share AS (
    SELECT order_status,
           orders,
           ROUND(100.0 * orders / SUM(orders) OVER (), 2) AS pct_of_orders,
           item_revenue,
           freight_revenue,
           total_revenue,
           ROUND(100.0 * total_revenue / SUM(total_revenue) OVER (), 2) AS pct_of_total_value,
           CASE WHEN order_status IN ('canceled', 'unavailable')
                THEN 'excluded' ELSE 'included' END AS revenue_treatment
    FROM status_counts
)
SELECT order_status,
       orders,
       pct_of_orders,
       item_revenue,
       freight_revenue,
       total_revenue,
       pct_of_total_value,
       revenue_treatment
FROM (
    SELECT order_status,
           orders,
           pct_of_orders,
           item_revenue,
           freight_revenue,
           total_revenue,
           pct_of_total_value,
           revenue_treatment
    FROM with_share
    UNION ALL
    SELECT 'canceled + unavailable (combined)',
           SUM(CASE WHEN order_status IN ('canceled', 'unavailable') THEN orders END),
           ROUND(SUM(CASE WHEN order_status IN ('canceled', 'unavailable') THEN pct_of_orders END), 2),
           ROUND(SUM(CASE WHEN order_status IN ('canceled', 'unavailable') THEN item_revenue END), 2),
           ROUND(SUM(CASE WHEN order_status IN ('canceled', 'unavailable') THEN freight_revenue END), 2),
           ROUND(SUM(CASE WHEN order_status IN ('canceled', 'unavailable') THEN total_revenue END), 2),
           ROUND(SUM(CASE WHEN order_status IN ('canceled', 'unavailable') THEN pct_of_total_value END), 2),
           'excluded'
    FROM with_share
)
ORDER BY CASE WHEN order_status LIKE '%combined%' THEN 0 ELSE 1 END, orders DESC;
