-- ============================================================================
-- Q08 | Customers with the highest lifetime revenue
-- Business question : Which customers generate the highest lifetime revenue?
-- Why it matters   : Identifies the customers worth protecting with service
--                    levels and loyalty treatment, and quantifies how top-heavy
--                    the customer base is (cumulative share column).
-- Techniques       : CTE over the person-level view, RANK(), window SUM() for
--                    cumulative share, date arithmetic for customer lifespan,
--                    scalar subquery for the revenue denominator.
-- Definitions      : lifetime = within the analysis window (2017-01..2018-08),
--                    valid orders only, item + freight. customer_unique_id is
--                    the person key; customer_id would split one person into
--                    several "customers".
-- Output           : top 20 customers.
-- ============================================================================

WITH base AS (
    SELECT customer_unique_id,
           n_orders,
           lifetime_revenue,
           avg_order_value,
           first_purchase_ts,
           last_purchase_ts,
           avg_review_score
    FROM v_customer_orders
),
ranked AS (
    SELECT customer_unique_id,
           n_orders,
           ROUND(lifetime_revenue, 2)                              AS lifetime_revenue,
           ROUND(avg_order_value, 2)                               AS avg_order_value,
           CAST(julianday(last_purchase_ts) - julianday(first_purchase_ts) AS INTEGER) AS active_days,
           first_purchase_ts,
           last_purchase_ts,
           ROUND(avg_review_score, 2)                              AS avg_review_score,
           RANK() OVER (ORDER BY lifetime_revenue DESC)            AS revenue_rank,
           ROUND(100.0 * lifetime_revenue
                 / (SELECT SUM(lifetime_revenue) FROM base), 4)    AS pct_of_total_revenue,
           ROUND(100.0 * SUM(lifetime_revenue) OVER (
                     ORDER BY lifetime_revenue DESC
                     ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW)
                 / (SELECT SUM(lifetime_revenue) FROM base), 2)    AS cumulative_pct
    FROM base
)
SELECT revenue_rank,
       substr(customer_unique_id, 1, 10) || '...' AS customer_key,
       n_orders,
       lifetime_revenue,
       avg_order_value,
       active_days,
       first_purchase_ts,
       last_purchase_ts,
       avg_review_score,
       pct_of_total_revenue,
       cumulative_pct
FROM ranked
ORDER BY revenue_rank
LIMIT 20;
