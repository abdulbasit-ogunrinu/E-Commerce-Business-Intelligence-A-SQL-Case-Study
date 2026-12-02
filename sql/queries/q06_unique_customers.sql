-- ============================================================================
-- Q06 | How many unique customers placed orders
-- Business question : How many unique customers are behind the orders?
-- Why it matters   : Olist issues a new customer_id for every order, so a naive
--                    COUNT(DISTINCT customer_id) equals the number of orders and
--                    overstates the customer base by ~3.5%. The person-level key
--                    is customer_unique_id. Getting this wrong inflates every
--                    acquisition and retention metric downstream.
-- Techniques       : COUNT(DISTINCT) at two different grains, CTE, HAVING to
--                    surface unusual buyers, scalar subqueries for the ratio.
-- Definitions      : orders = valid orders in the analysis window;
--                    unique customers = DISTINCT customer_unique_id.
-- Output           : a single KPI row.
-- ============================================================================

WITH order_level AS (
    SELECT customer_id,
           customer_unique_id
    FROM v_orders
    WHERE in_window = 1
      AND is_valid_sale = 1
),
per_person AS (
    SELECT customer_unique_id,
           COUNT(*) AS n_orders
    FROM order_level
    GROUP BY customer_unique_id
)
SELECT (SELECT COUNT(*) FROM order_level)                                       AS order_records,
       COUNT(*)                                                                 AS unique_customers,
       ROUND(1.0 * (SELECT COUNT(*) FROM order_level) / COUNT(*), 3)            AS orders_per_customer,
       ROUND(100.0 * (1 - 1.0 * COUNT(*) / (SELECT COUNT(*) FROM order_level)), 2) AS order_reuse_pct,
       MAX(n_orders)                                                            AS max_orders_one_customer,
       MIN(n_orders)                                                            AS min_orders_one_customer,
       ROUND(AVG(n_orders), 3)                                                  AS avg_orders_per_customer,
       (SELECT COUNT(*) FROM per_person WHERE n_orders >= 5)                    AS customers_with_5plus_orders
FROM per_person;
