-- ============================================================================
-- Q13 | Sellers with the highest late-delivery rates
-- Business question : Which sellers have the highest late-delivery rates?
-- Why it matters   : A marketplace cannot fix delivery at the platform level
--                    alone. Naming the sellers whose dispatch behaviour drives
--                    late deliveries supports ranking penalties, coaching or
--                    removal, and separates seller-caused delay from carrier
--                    delay.
-- Techniques       : item-grain join, HAVING for a minimum sample, RANK(),
--                    conditional aggregation on DISTINCT orders, comparison of
--                    handling time (purchase -> carrier) with transit time
--                    (carrier -> customer) to locate the delay.
-- Definitions      : shipped_late_pct = share of a seller's delivered orders
--                    where the item left the seller after its shipping_limit_date.
--                    late_pct = share delivered after the customer estimate.
--                    Only sellers with >= 50 delivered orders are ranked.
-- Output           : 15 sellers with the worst late rate.
-- ============================================================================

WITH seller_orders AS (
    SELECT oi.seller_id,
           oi.order_id,
           MAX(CASE WHEN o.is_late = 1 THEN 1 ELSE 0 END) AS order_late,
           MAX(o.handling_days)                           AS handling_days,
           MAX(o.transit_days)                            AS transit_days,
           MAX(o.delivery_days)                           AS delivery_days,
           -- did the item leave the seller after the promised ship date?
           MAX(CASE WHEN o.delivered_carrier_ts IS NOT NULL
                         AND oi.shipping_limit_ts IS NOT NULL
                         AND julianday(o.delivered_carrier_ts) > julianday(oi.shipping_limit_ts)
                    THEN 1 ELSE 0 END) AS shipped_late
    FROM order_items oi
    JOIN v_orders o ON o.order_id = oi.order_id
    WHERE o.order_status NOT IN ('canceled', 'unavailable')
      AND o.delivered_customer_ts IS NOT NULL
      AND o.purchase_ts >= '2017-01-01'
      AND o.purchase_ts <  '2018-09-01'
    GROUP BY oi.seller_id, oi.order_id
),
seller_stats AS (
    SELECT seller_id,
           COUNT(*)                                  AS delivered_orders,
           SUM(order_late)                           AS late_orders,
           ROUND(100.0 * SUM(order_late) / COUNT(*), 2)     AS late_pct,
           SUM(shipped_late)                         AS shipped_late_orders,
           ROUND(100.0 * SUM(shipped_late) / COUNT(*), 2)   AS shipped_late_pct,
           ROUND(AVG(handling_days), 1)              AS avg_handling_days,
           ROUND(AVG(transit_days), 1)               AS avg_transit_days,
           ROUND(AVG(delivery_days), 1)              AS avg_delivery_days
    FROM seller_orders
    GROUP BY seller_id
    HAVING COUNT(*) >= 50
)
SELECT RANK() OVER (ORDER BY late_pct DESC) AS worst_rank,
       seller_id,
       delivered_orders,
       late_orders,
       late_pct,
       shipped_late_pct,
       avg_handling_days,
       avg_transit_days,
       avg_delivery_days
FROM seller_stats
ORDER BY worst_rank, seller_id
LIMIT 15;
