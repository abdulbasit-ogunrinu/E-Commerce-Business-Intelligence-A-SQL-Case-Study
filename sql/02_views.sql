-- ============================================================================
--  Olist E-Commerce Business Intelligence  |  02_views.sql
--
--  These views fix the two things that most often go wrong in Olist analysis:
--
--   1. JOIN DUPLICATION. An order can have many items, many payment rows and
--      several review rows. Each child table is aggregated to ORDER GRAIN
--      (or ITEM GRAIN) *before* it is joined, so revenue is never multiplied.
--
--   2. METRIC DEFINITIONS. Every query in this project reads its revenue and
--      delivery metrics from these views, so "revenue", "late" and
--      "delivered" mean the same thing in all 15 answers.
--
--  Definitions used throughout
--  ---------------------------
--  item_revenue   : SUM(order_items.price)        -> merchandise value only
--  freight_revenue: SUM(order_items.freight_value)-> what the customer pays to ship
--  order_total    : item_revenue + freight_revenue (excludes payment-level noise)
--  valid sale     : order_status NOT IN ('canceled','unavailable')
--  delivered      : delivered_customer_ts IS NOT NULL
--  late           : delivered after the promised estimated_delivery_ts
-- ============================================================================

DROP VIEW IF EXISTS v_order_items;
DROP VIEW IF EXISTS v_orders;
DROP VIEW IF EXISTS v_order_reviews;
DROP VIEW IF EXISTS v_customer_orders;

-- ---------------------------------------------------------------------------
-- v_order_reviews : exactly one review per order (most recently answered)
-- ---------------------------------------------------------------------------
CREATE VIEW v_order_reviews AS
SELECT order_id,
       review_id,
       review_score,
       comment_message,
       review_creation_ts,
       review_answer_ts,
       n_reviews
FROM (
    SELECT r.*,
           COUNT(*) OVER (PARTITION BY order_id) AS n_reviews,
           ROW_NUMBER() OVER (
               PARTITION BY order_id
               ORDER BY COALESCE(review_answer_ts, review_creation_ts) DESC,
                        review_pk DESC
           ) AS rn
    FROM reviews r
)
WHERE rn = 1;

-- ---------------------------------------------------------------------------
-- v_orders : one row per order, with money, delivery and feedback metrics
-- ---------------------------------------------------------------------------
CREATE VIEW v_orders AS
WITH item_agg AS (
    SELECT order_id,
           COUNT(*)                    AS n_items,
           COUNT(DISTINCT product_id)  AS n_products,
           COUNT(DISTINCT seller_id)   AS n_sellers,
           SUM(price)                  AS item_revenue,
           SUM(freight_value)          AS freight_revenue
    FROM order_items
    GROUP BY order_id
),
pay_agg AS (
    SELECT order_id,
           SUM(payment_value)          AS payment_total,
           COUNT(*)                    AS n_payments,
           MAX(payment_installments)   AS max_installments,
           GROUP_CONCAT(DISTINCT payment_type) AS payment_types
    FROM payments
    GROUP BY order_id
)
SELECT o.order_id,
       o.customer_id,
       c.customer_unique_id,
       c.city                       AS customer_city,
       c.state                      AS customer_state,
       o.order_status,
       o.purchase_ts,
       o.approved_ts,
       o.delivered_carrier_ts,
       o.delivered_customer_ts,
       o.estimated_delivery_ts,
       -- date spine helpers -------------------------------------------------
       strftime('%Y', o.purchase_ts)              AS purchase_year,
       strftime('%Y-%m', o.purchase_ts)           AS purchase_month,
       strftime('%Y-%W', o.purchase_ts)           AS purchase_week,
       date(o.purchase_ts)                        AS purchase_date,
       -- money --------------------------------------------------------------
       COALESCE(i.n_items, 0)                     AS n_items,
       COALESCE(i.n_products, 0)                  AS n_products,
       COALESCE(i.n_sellers, 0)                   AS n_sellers,
       COALESCE(i.item_revenue, 0.0)               AS item_revenue,
       COALESCE(i.freight_revenue, 0.0)            AS freight_revenue,
       COALESCE(i.item_revenue, 0.0)
           + COALESCE(i.freight_revenue, 0.0)      AS order_total,
       p.payment_total,
       p.n_payments,
       p.max_installments,
       p.payment_types,
       -- business flags -----------------------------------------------------
       CASE WHEN o.order_status NOT IN ('canceled', 'unavailable')
            THEN 1 ELSE 0 END                     AS is_valid_sale,
       CASE WHEN o.delivered_customer_ts IS NOT NULL
            THEN 1 ELSE 0 END                     AS is_delivered,
       -- analysis window: the 20 complete months 2017-01 .. 2018-08.
       -- 2016-09..2016-12 and 2018-09..2018-10 are partial months in the source
       -- data and are excluded from trend/revenue comparisons (see Q01).
       CASE WHEN o.purchase_ts >= '2017-01-01'
                 AND o.purchase_ts <  '2018-09-01'
            THEN 1 ELSE 0 END                     AS in_window,
       -- delivery timing (days, positive = later than the reference date) ----
       ROUND(julianday(o.delivered_customer_ts) - julianday(o.purchase_ts), 2)
                                                  AS delivery_days,
       ROUND(julianday(o.delivered_carrier_ts) - julianday(o.purchase_ts), 2)
                                                  AS handling_days,
       ROUND(julianday(o.delivered_customer_ts) - julianday(o.delivered_carrier_ts), 2)
                                                  AS transit_days,
       ROUND(julianday(o.estimated_delivery_ts) - julianday(o.purchase_ts), 2)
                                                  AS promised_days,
       ROUND(julianday(o.delivered_customer_ts) - julianday(o.estimated_delivery_ts), 2)
                                                  AS delay_days,
       CASE WHEN o.delivered_customer_ts IS NOT NULL
                 AND o.estimated_delivery_ts IS NOT NULL
                 AND julianday(o.delivered_customer_ts) > julianday(o.estimated_delivery_ts)
            THEN 1 ELSE 0 END                     AS is_late,
       r.review_score,
       r.n_reviews                               AS n_review_rows
FROM orders o
JOIN customers c        ON c.customer_id = o.customer_id
LEFT JOIN item_agg i    ON i.order_id     = o.order_id
LEFT JOIN pay_agg p     ON p.order_id     = o.order_id
LEFT JOIN v_order_reviews r ON r.order_id = o.order_id;

-- ---------------------------------------------------------------------------
-- v_order_items : one row per line item, carrying order + delivery context
-- ---------------------------------------------------------------------------
CREATE VIEW v_order_items AS
SELECT oi.order_id,
       oi.order_item_id,
       oi.product_id,
       COALESCE(pc.category_name_english, 'unclassified') AS category,
       pc.category_name                                  AS category_pt,
       oi.seller_id,
       s.state                       AS seller_state,
       v.customer_state,
       v.order_status,
       v.purchase_month,
       v.purchase_ts,
       oi.shipping_limit_ts,
       oi.price,
       oi.freight_value,
       oi.price + oi.freight_value   AS item_total,
       v.is_valid_sale,
       v.is_delivered,
       v.delivery_days,
       v.promised_days,
       v.delay_days,
       v.is_late,
       v.review_score
FROM order_items oi
JOIN v_orders v          ON v.order_id   = oi.order_id
JOIN products p          ON p.product_id = oi.product_id
LEFT JOIN categories pc  ON pc.category_name = p.category_name
LEFT JOIN sellers s      ON s.seller_id = oi.seller_id;

-- ---------------------------------------------------------------------------
-- v_customer_orders : person-level order history (customer_unique_id grain)
-- This is the base table for every retention / RFM question.
-- Scope: analysis window and valid sales only, so frequency, recency and
-- monetary values share one consistent observation period.
-- ---------------------------------------------------------------------------
CREATE VIEW v_customer_orders AS
SELECT customer_unique_id,
       COUNT(*)                                              AS n_orders,
       COUNT(DISTINCT purchase_month)                        AS n_active_months,
       MIN(purchase_ts)                                      AS first_purchase_ts,
       MAX(purchase_ts)                                      AS last_purchase_ts,
       SUM(CASE WHEN is_valid_sale = 1 THEN order_total ELSE 0 END) AS lifetime_revenue,
       SUM(CASE WHEN is_valid_sale = 1 THEN item_revenue ELSE 0 END) AS lifetime_item_revenue,
       SUM(is_valid_sale)                                    AS n_valid_orders,
       AVG(CASE WHEN is_valid_sale = 1 THEN order_total END)  AS avg_order_value,
       AVG(review_score)                                     AS avg_review_score,
       SUM(CASE WHEN is_late = 1 THEN 1 ELSE 0 END)          AS n_late_orders
FROM v_orders
WHERE in_window = 1 AND is_valid_sale = 1
GROUP BY customer_unique_id;
