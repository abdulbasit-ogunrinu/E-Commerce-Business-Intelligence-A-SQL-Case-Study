-- ============================================================================
-- Q05 | Sellers contributing the most revenue
-- Business question : Which sellers contribute the most to total revenue?
-- Why it matters   : Marketplace revenue is usually carried by a small number of
--                    sellers. The cumulative-share column shows exactly how
--                    dependent the business is on its top sellers, which is a
--                    concentration risk (and a negotiation lever).
-- Techniques       : multi-table join (order_items -> orders -> sellers),
--                    GROUP BY + HAVING, RANK(), running-total window for
--                    cumulative revenue share, scalar subquery for the share
--                    denominator.
-- Definitions      : item revenue on valid orders inside the analysis window.
--                    Sellers are ranked on merchandise value; freight is shown
--                    separately because it is not seller income on Olist.
-- Output           : top 20 sellers by item revenue.
-- ============================================================================

WITH seller_revenue AS (
    SELECT oi.seller_id,
           COALESCE(s.state, 'n/a')     AS seller_state,
           COUNT(DISTINCT oi.order_id)  AS orders,
           COUNT(*)                     AS items,
           ROUND(SUM(oi.price), 2)      AS item_revenue,
           ROUND(SUM(oi.freight_value), 2) AS freight_revenue,
           ROUND(AVG(oi.price), 2)      AS avg_item_price
    FROM order_items oi
    JOIN orders o       ON o.order_id  = oi.order_id
    LEFT JOIN sellers s ON s.seller_id = oi.seller_id
    WHERE o.order_status NOT IN ('canceled', 'unavailable')
      AND o.purchase_ts >= '2017-01-01'
      AND o.purchase_ts <  '2018-09-01'
    GROUP BY oi.seller_id, s.state
    HAVING SUM(oi.price) > 0
),
ranked AS (
    SELECT seller_id,
           seller_state,
           orders,
           items,
           item_revenue,
           avg_item_price,
           freight_revenue,
           RANK() OVER (ORDER BY item_revenue DESC) AS revenue_rank,
           ROUND(100.0 * item_revenue
                 / (SELECT SUM(item_revenue) FROM seller_revenue), 3) AS pct_of_revenue,
           ROUND(100.0 * SUM(item_revenue) OVER (
                     ORDER BY item_revenue DESC
                     ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW)
                 / (SELECT SUM(item_revenue) FROM seller_revenue), 2) AS cumulative_pct
    FROM seller_revenue
)
SELECT revenue_rank,
       seller_id,
       seller_state,
       orders,
       items,
       item_revenue,
       avg_item_price,
       freight_revenue,
       pct_of_revenue,
       cumulative_pct
FROM ranked
ORDER BY revenue_rank
LIMIT 20;
