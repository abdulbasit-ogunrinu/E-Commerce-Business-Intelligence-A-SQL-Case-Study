-- ============================================================================
-- Q02 | Revenue by product category
-- Business question : Which product categories generate the highest revenue?
-- Why it matters    : Shows where the assortment actually makes money, and how
--                     concentrated that revenue is. A category that is 40% of
--                     revenue is a supply-chain priority; a long tail of 1%
--                     categories is a simplification opportunity.
-- Techniques        : multi-table INNER JOIN (order_items -> orders -> products)
--                     with LEFT JOIN to the category translation table,
--                     GROUP BY, window RANK(), window SUM() for share and a
--                     running-total window for cumulative share.
-- Definitions       : item revenue (merchandise only) on valid orders inside the
--                     analysis window. Freight is reported separately so
--                     category revenue is not distorted by shipping cost.
-- Output            : top 15 categories by item revenue.
-- ============================================================================

WITH category_revenue AS (
    SELECT COALESCE(cat.category_name_english, 'unclassified') AS category,
           COUNT(DISTINCT oi.order_id)                          AS orders,
           COUNT(*)                                             AS items,
           ROUND(SUM(oi.price), 2)                              AS item_revenue,
           ROUND(SUM(oi.freight_value), 2)                      AS freight_revenue,
           ROUND(AVG(oi.price), 2)                              AS avg_item_price
    FROM order_items oi
    JOIN orders   o   ON o.order_id   = oi.order_id
    JOIN products p   ON p.product_id = oi.product_id
    LEFT JOIN categories cat ON cat.category_name = p.category_name
    WHERE o.order_status NOT IN ('canceled', 'unavailable')
      AND o.purchase_ts >= '2017-01-01'
      AND o.purchase_ts <  '2018-09-01'
    GROUP BY COALESCE(cat.category_name_english, 'unclassified')
),
ranked AS (
    SELECT category,
           orders,
           items,
           item_revenue,
           freight_revenue,
           avg_item_price,
           RANK() OVER (ORDER BY item_revenue DESC) AS revenue_rank,
           ROUND(100.0 * item_revenue / SUM(item_revenue) OVER (), 2) AS pct_of_revenue,
           ROUND(
               100.0 * SUM(item_revenue) OVER (
                   ORDER BY item_revenue DESC
                   ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
               ) / SUM(item_revenue) OVER (), 2
           ) AS cumulative_pct
    FROM category_revenue
)
SELECT revenue_rank,
       category,
       orders,
       items,
       item_revenue,
       avg_item_price,
       freight_revenue,
       pct_of_revenue,
       cumulative_pct
FROM ranked
ORDER BY revenue_rank
LIMIT 15;
