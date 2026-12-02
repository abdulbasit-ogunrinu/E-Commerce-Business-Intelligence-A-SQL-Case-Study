-- ============================================================================
-- Q09 | Time between purchases
-- Business question : How long does it take customers to make another purchase?
-- Why it matters   : The answer sets the window for win-back campaigns and the
--                    90/180/365-day breakpoints used in retention reporting.
--                    The gap distribution, not just the average, matters: a mean
--                    pulled by a few long gaps misleads.
-- Techniques       : LEAD() to read the next order for the same customer,
--                    ROW_NUMBER() + COUNT() OVER () to compute median and
--                    quartiles without a percentile function, CTE chaining,
--                    date difference with julianday().
-- Definitions      : gap = days between consecutive valid orders of the same
--                    customer_unique_id, inside the analysis window. Only
--                    customers with >= 2 orders contribute a gap.
-- Output           : a single KPI row (counts, mean, median, quartiles,
--                    share of gaps within 30/90/180 days).
-- ============================================================================

WITH sequenced AS (
    SELECT customer_unique_id,
           purchase_ts,
           LEAD(purchase_ts) OVER (
               PARTITION BY customer_unique_id
               ORDER BY purchase_ts
           ) AS next_purchase_ts,
           COUNT(*) OVER (PARTITION BY customer_unique_id) AS n_orders
    FROM v_orders
    WHERE in_window = 1
      AND is_valid_sale = 1
),
gaps AS (
    SELECT ROUND(julianday(next_purchase_ts) - julianday(purchase_ts), 2) AS days_to_next
    FROM sequenced
    WHERE n_orders > 1
      AND next_purchase_ts IS NOT NULL
),
ranked AS (
    SELECT days_to_next,
           ROW_NUMBER() OVER (ORDER BY days_to_next) AS rn,
           COUNT(*)    OVER ()                       AS n
    FROM gaps
)
SELECT COUNT(*)                                                              AS repeat_purchase_pairs,
       ROUND(AVG(days_to_next), 1)                                           AS avg_days,
       ROUND(AVG(CASE WHEN rn IN ((n + 1) / 2, (n + 2) / 2)
                      THEN days_to_next END), 1)                             AS median_days,
       ROUND(AVG(CASE WHEN rn IN (CAST(n * 0.25 AS INT), CAST(n * 0.25 AS INT) + 1)
                      THEN days_to_next END), 1)                             AS p25_days,
       ROUND(AVG(CASE WHEN rn IN (CAST(n * 0.75 AS INT), CAST(n * 0.75 AS INT) + 1)
                      THEN days_to_next END), 1)                             AS p75_days,
       MIN(days_to_next)                                                     AS fastest_days,
       MAX(days_to_next)                                                     AS slowest_days,
       ROUND(100.0 * SUM(CASE WHEN days_to_next <= 30  THEN 1 ELSE 0 END) / COUNT(*), 1) AS pct_within_30d,
       ROUND(100.0 * SUM(CASE WHEN days_to_next <= 90  THEN 1 ELSE 0 END) / COUNT(*), 1) AS pct_within_90d,
       ROUND(100.0 * SUM(CASE WHEN days_to_next <= 180 THEN 1 ELSE 0 END) / COUNT(*), 1) AS pct_within_180d
FROM ranked;
