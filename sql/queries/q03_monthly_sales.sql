-- ============================================================================
-- Q03 | Highest and lowest sales months
-- Business question : Which months record the highest and lowest sales?
-- Why it matters    : Turns a revenue total into a trend, so seasonality,
--                     campaign peaks (e.g. Black Friday) and post-peak dips are
--                     visible and can be planned for in stock and staffing.
-- Techniques        : date bucketing with strftime(), CTE, LAG() for
--                     month-on-month growth, RANK() for best/worst months,
--                     window SUM() for each month's share of period revenue.
-- Definitions       : analysis window only, so no partial month can be ranked
--                     best or worst. Revenue = item + freight on valid orders.
-- Output            : one row per month, chronological, with rank columns.
-- ============================================================================

WITH monthly AS (
    SELECT purchase_month              AS month,
           COUNT(*)                    AS orders,
           ROUND(SUM(item_revenue), 2) AS item_revenue,
           ROUND(SUM(order_total), 2)  AS total_revenue,
           ROUND(AVG(order_total), 2)  AS avg_order_value
    FROM v_orders
    WHERE in_window = 1
      AND is_valid_sale = 1
    GROUP BY purchase_month
),
trend AS (
    SELECT month,
           orders,
           item_revenue,
           total_revenue,
           avg_order_value,
           LAG(total_revenue) OVER (ORDER BY month) AS prev_month_revenue,
           ROUND(
               100.0 * (total_revenue - LAG(total_revenue) OVER (ORDER BY month))
                     / NULLIF(LAG(total_revenue) OVER (ORDER BY month), 0), 2
           ) AS mom_growth_pct,
           RANK() OVER (ORDER BY total_revenue DESC) AS rank_high,
           RANK() OVER (ORDER BY total_revenue ASC)  AS rank_low,
           ROUND(100.0 * total_revenue / SUM(total_revenue) OVER (), 2) AS pct_of_period_revenue
    FROM monthly
)
SELECT month,
       orders,
       item_revenue,
       total_revenue,
       avg_order_value,
       prev_month_revenue,
       mom_growth_pct,
       pct_of_period_revenue,
       rank_high,
       rank_low
FROM trend
ORDER BY month;
