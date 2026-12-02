-- ============================================================================
-- Q14 | Delivery delay vs customer review score
-- Business question : How do delivery delays relate to customer review scores?
-- Why it matters   : Converts delivery performance into a customer-satisfaction
--                    argument. If average review score falls sharply once an
--                    order is more than a week late, the 7-day mark is a
--                    service-level target, not an arbitrary SLA.
-- Techniques       : LEFT JOIN from orders to reviews (some orders were never
--                    reviewed and some carry more than one review, so orders
--                    are LEFT JOINed to a one-review-per-order view: delivery
--                    counts never depend on review availability), CASE WHEN
--                    bucketing of delay, date arithmetic, conditional
--                    aggregation for the 1-2 star and 5 star shares.
-- Definitions      : delay_days = delivered date - estimated date (positive =
--                    late). Buckets are compared on review coverage and mean
--                    score. This is an ASSOCIATION, not proof of causation:
--                    late orders may differ in other ways (region, seller,
--                    product), which is why the volume column is included.
-- Output           : one row per delay bucket, from earliest to latest.
-- ============================================================================

WITH joined AS (
    SELECT o.order_id,
           r.review_score,
           ROUND(julianday(o.delivered_customer_ts) - julianday(o.estimated_delivery_ts), 1) AS delay_days,
           ROUND(julianday(o.delivered_customer_ts) - julianday(o.purchase_ts), 1)           AS delivery_days,
           CASE
               WHEN o.delivered_customer_ts IS NULL           THEN '6. not delivered'
               WHEN julianday(o.delivered_customer_ts) <= julianday(o.estimated_delivery_ts) - 15
                                                              THEN '1. 15+ days early'
               WHEN julianday(o.delivered_customer_ts) <= julianday(o.estimated_delivery_ts)
                                                              THEN '2. on time (early to 0)'
               WHEN julianday(o.delivered_customer_ts) <= julianday(o.estimated_delivery_ts) + 7
                                                              THEN '3. 1-7 days late'
               WHEN julianday(o.delivered_customer_ts) <= julianday(o.estimated_delivery_ts) + 15
                                                              THEN '4. 8-15 days late'
               ELSE                                                '5. 15+ days late'
           END AS delay_bucket
    FROM orders o
    LEFT JOIN v_order_reviews r ON r.order_id = o.order_id
    WHERE o.order_status NOT IN ('canceled', 'unavailable')
      AND o.purchase_ts >= '2017-01-01'
      AND o.purchase_ts <  '2018-09-01'
)
SELECT delay_bucket,
       COUNT(*)                                                        AS orders,
       COUNT(review_score)                                              AS reviewed_orders,
       ROUND(100.0 * COUNT(review_score) / COUNT(*), 1)                 AS review_coverage_pct,
       ROUND(AVG(review_score), 2)                                      AS avg_review_score,
       COUNT(CASE WHEN review_score <= 2 THEN 1 END)                    AS low_score_orders,
       ROUND(100.0 * COUNT(CASE WHEN review_score <= 2 THEN 1 END)
             / NULLIF(COUNT(review_score), 0), 1)                       AS pct_1_2_star,
       ROUND(100.0 * COUNT(CASE WHEN review_score = 5 THEN 1 END)
             / NULLIF(COUNT(review_score), 0), 1)                       AS pct_5_star,
       ROUND(AVG(delivery_days), 1)                                     AS avg_delivery_days,
       ROUND(AVG(delay_days), 1)                                        AS avg_delay_days
FROM joined
GROUP BY delay_bucket
ORDER BY delay_bucket;
