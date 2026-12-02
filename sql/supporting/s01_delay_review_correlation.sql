-- ============================================================================
-- S01 | Supporting analysis: strength of the delivery-delay / review-score link
-- Not one of the 15 core questions. It quantifies the association reported in
-- Q14 so the findings can state a correlation coefficient next to the buckets.
-- Technique: Pearson correlation computed with plain SQL aggregates.
--           r = (n*SUM(xy) - SUM(x)*SUM(y)) / sqrt((n*SUM(x^2)-SUM(x)^2) *
--                                                  (n*SUM(y^2)-SUM(y)^2))
-- Scope    : delivered orders in the analysis window that have a review.
-- ============================================================================

WITH pairs AS (
    SELECT r.review_score,
           julianday(o.delivered_customer_ts) - julianday(o.estimated_delivery_ts) AS delay_days
    FROM orders o
    JOIN v_order_reviews r ON r.order_id = o.order_id
    WHERE o.order_status NOT IN ('canceled', 'unavailable')
      AND o.delivered_customer_ts IS NOT NULL
      AND o.purchase_ts >= '2017-01-01'
      AND o.purchase_ts <  '2018-09-01'
)
SELECT COUNT(*)                                                   AS reviewed_delivered_orders,
       ROUND(AVG(delay_days), 2)                                  AS avg_delay_days,
       ROUND(AVG(review_score), 2)                                AS avg_review_score,
       ROUND(
           (COUNT(*) * SUM(delay_days * review_score)
                     - SUM(delay_days) * SUM(review_score))
           / SQRT(
               (COUNT(*) * SUM(delay_days * delay_days) - SUM(delay_days) * SUM(delay_days))
             * (COUNT(*) * SUM(review_score * review_score) - SUM(review_score) * SUM(review_score))
           ), 3)                                                  AS pearson_r_delay_vs_score
FROM pairs;
