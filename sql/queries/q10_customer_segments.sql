-- ============================================================================
-- Q10 | Customer segments and their revenue contribution
-- Business question : Which customer segments contribute the most revenue?
-- Why it matters   : A revenue total hides the fact that a small, recent,
--                    multi-order segment usually carries the business while a
--                    large dormant segment sits idle. Segmentation turns that
--                    into targeting decisions: who to reward, who to win back,
--                    who to write off.
-- Techniques       : CTE chain, CASE WHEN segmentation rules on recency and
--                    frequency, NTILE(5) for a monetary value score,
--                    percentage-of-total via window SUM().
-- Definitions      : recency  = days between the customer's last order and the
--                                 dataset's last purchase date;
--                    frequency = number of valid orders in the analysis window;
--                    monetary  = lifetime revenue, scored 1-5 with NTILE(5)
--                                 (5 = top 20% of spenders).
--                    Segment names are explicit business rules, not black-box
--                    clusters, so a manager can read them.
-- Output           : one row per segment, largest revenue first.
-- ============================================================================

WITH as_of AS (
    SELECT MAX(purchase_ts) AS last_purchase_in_data FROM v_orders
),
customers AS (
    SELECT co.customer_unique_id,
           co.n_orders,
           co.lifetime_revenue,
           co.avg_order_value,
           co.avg_review_score,
           CAST(julianday((SELECT last_purchase_in_data FROM as_of))
                - julianday(co.last_purchase_ts) AS INTEGER) AS recency_days
    FROM v_customer_orders co
),
scored AS (
    SELECT *,
           NTILE(5) OVER (ORDER BY lifetime_revenue ASC) AS monetary_score,
           CASE
               WHEN recency_days <= 90  AND n_orders >= 3 THEN 'Active repeat (3+ orders)'
               WHEN recency_days <= 90  AND n_orders = 2  THEN 'Active twice-buyer'
               WHEN recency_days <= 90                    THEN 'New / one-time (last 90 days)'
               WHEN recency_days <= 365 AND n_orders >= 2 THEN 'Lapsing repeat'
               WHEN recency_days <= 365                   THEN 'Lapsing one-time'
               WHEN n_orders >= 2                         THEN 'Dormant repeat'
               ELSE                                            'Dormant one-time'
           END AS segment
    FROM customers
)
SELECT segment,
       COUNT(*)                                                          AS customers,
       ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 2)                AS pct_of_customers,
       ROUND(SUM(lifetime_revenue), 2)                                   AS revenue,
       ROUND(100.0 * SUM(lifetime_revenue)
             / SUM(SUM(lifetime_revenue)) OVER (), 2)                    AS pct_of_revenue,
       ROUND(AVG(n_orders), 2)                                           AS avg_orders,
       ROUND(AVG(lifetime_revenue), 2)                                   AS avg_revenue_per_customer,
       ROUND(AVG(recency_days), 0)                                       AS avg_recency_days,
       ROUND(AVG(monetary_score), 2)                                     AS avg_monetary_score,
       ROUND(AVG(avg_review_score), 2)                                   AS avg_review_score
FROM scored
GROUP BY segment
ORDER BY revenue DESC;
