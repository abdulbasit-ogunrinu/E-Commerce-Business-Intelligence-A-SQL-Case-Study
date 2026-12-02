-- ============================================================================
-- Q01 | Total revenue over the analysis period
-- Business question : How much revenue did the business generate?
-- Why it matters    : Revenue is the headline KPI. Before it can be trusted it
--                     needs a stated scope (which months) and a stated basis
--                     (which order statuses). Both are made explicit here.
-- Techniques        : CTE, CASE WHEN bucketing, conditional aggregation,
--                     scalar subquery, UNION ALL reconciliation row.
-- Definitions       : - item_revenue  = SUM(order_items.price)      (merchandise)
--                     - freight       = SUM(order_items.freight_value)
--                     - total         = item_revenue + freight
--                     - valid sale    = status NOT IN ('canceled','unavailable')
--                     - analysis period = 2017-01-01 .. 2018-08-31 (20 complete
--                       months). 2016-09..2016-12 and 2018-09..2018-10 are
--                       partial months in the source extract and are shown
--                       separately so the headline number cannot be inflated or
--                       diluted by them.
-- Output            : one row per scope + an all-data reconciliation row.
-- ============================================================================

WITH scoped AS (
    SELECT
        CASE
            WHEN in_window = 1                       THEN '1. analysis window 2017-01..2018-08'
            WHEN purchase_date < '2017-01-01'        THEN '0. pre-window 2016-09..2016-12'
            ELSE                                          '2. post-window 2018-09..2018-10'
        END AS period_scope,
        is_valid_sale,
        item_revenue,
        freight_revenue,
        order_total
    FROM v_orders
),
by_scope AS (
    SELECT period_scope,
           COUNT(*)                                                            AS orders,
           SUM(is_valid_sale)                                                  AS valid_orders,
           ROUND(SUM(CASE WHEN is_valid_sale = 1 THEN item_revenue     END), 2) AS item_revenue,
           ROUND(SUM(CASE WHEN is_valid_sale = 1 THEN freight_revenue  END), 2) AS freight_revenue,
           ROUND(SUM(CASE WHEN is_valid_sale = 1 THEN order_total      END), 2) AS total_revenue,
           ROUND(AVG(CASE WHEN is_valid_sale = 1 THEN order_total      END), 2) AS avg_order_value
    FROM scoped
    GROUP BY period_scope
),
all_data AS (
    SELECT '3. all data in extract' AS period_scope,
           COUNT(*)                                                            AS orders,
           SUM(is_valid_sale)                                                  AS valid_orders,
           ROUND(SUM(CASE WHEN is_valid_sale = 1 THEN item_revenue    END), 2) AS item_revenue,
           ROUND(SUM(CASE WHEN is_valid_sale = 1 THEN freight_revenue END), 2) AS freight_revenue,
           ROUND(SUM(CASE WHEN is_valid_sale = 1 THEN order_total     END), 2) AS total_revenue,
           ROUND(AVG(CASE WHEN is_valid_sale = 1 THEN order_total     END), 2) AS avg_order_value
    FROM scoped
)
SELECT period_scope,
       orders,
       valid_orders,
       item_revenue,
       freight_revenue,
       total_revenue,
       avg_order_value,
       ROUND(100.0 * total_revenue / (SELECT SUM(total_revenue) FROM by_scope), 2) AS pct_of_period_revenue,
       ROUND(100.0 * freight_revenue / NULLIF(total_revenue, 0), 2)                AS freight_pct_of_revenue
FROM (SELECT * FROM by_scope UNION ALL SELECT * FROM all_data)
ORDER BY period_scope;
