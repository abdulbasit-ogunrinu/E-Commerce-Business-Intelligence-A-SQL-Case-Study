# Data Quality Report

Generated: 2026-12-01 22:57 UTC  
Database: `data/olist.db` (SQLite)

## 1. Row counts after cleaning

| Table | Rows |
|---|---:|
| geolocation | 19,177 |
| categories | 74 |
| customers | 99,441 |
| sellers | 3,095 |
| products | 32,951 |
| orders | 99,441 |
| order_items | 112,650 |
| payments | 103,886 |
| reviews | 100,000 |

## 2. Integrity checks

Checks run over the whole extract. Revenue figures elsewhere in this project use the
analysis window (2017-01-01 to 2018-08-31) and exclude cancelled / unavailable orders.

| Check | Result |
|---|---:|
| orders without a customer | 0 |
| items without an order | 0 |
| items without a product | 0 |
| items without a seller | 0 |
| payments without an order | 0 |
| reviews without an order | 0 |
| orders without any item | 775 |
| orders without a payment | 1 |
| delivered before purchase | 0 |
| delivered after estimate (late) | 7,827 |
| purchase outside 2016-2018 | 0 |
| foreign key violations | 0 |
| PRAGMA integrity_check | ok |

## 3. Payment reconciliation

`SUM(payments.payment_value)` per order versus `SUM(price + freight_value)` per order:

- Orders reconciled within R$0.01: **98,285 of 98,665 (99.61%)**
- Average gap: R$ 0.03 (positive = customer paid more than item + freight)
- Largest absolute gap: R$ 182.81

The residual gaps are expected: Olist records vouchers and partial refunds as payment
rows, and freight is charged per item. Revenue in this project is therefore defined on
`order_items` (merchandise + freight) and payments are not summed into revenue, which
avoids double counting.

## 4. Order status distribution

| order_status | orders | share |
|---|---:|---:|
| delivered | 96,478 | 97.02% |
| shipped | 1,107 | 1.11% |
| canceled | 625 | 0.63% |
| unavailable | 609 | 0.61% |
| invoiced | 314 | 0.32% |
| processing | 301 | 0.30% |
| created | 5 | 0.01% |
| approved | 2 | 0.00% |

## 5. Cleaning decisions applied at load time

| Issue in the raw data | Decision |
|---|---|
| `customers.customer_id` is unique per order, not per person | Added `customer_unique_id`; all retention analysis uses it |
| `geolocation` has ~1,000,163 rows for ~19,000 ZIP prefixes, with conflicting coordinates | Collapsed to one row per prefix (mean lat/lng, modal city/state) |
| 610 products have no category | Mapped to the `unknown` category so the FK holds |
| 2 product categories missing from the translation file | Kept with a title-cased fallback name |
| Some customer/seller ZIPs never appear in geolocation | 162 placeholder geo rows inserted (NULL coordinates) to keep referential integrity |
| 827 review rows share a `review_id` with another row; 555 orders have several reviews | Raw grain preserved with a surrogate key; `v_order_reviews` keeps the latest answered review per order |
| Timestamps stored as text with mixed precision | Normalised to `YYYY-MM-DD HH:MM:SS`; unparseable values set to NULL |
| Orders with no items / no payments exist | Kept, and every revenue query filters on `is_valid_sale` / `is_delivered` |

## 6. Revenue baseline used by all queries

| Scope | Valid orders | Item revenue | Freight | Total revenue |
|---|---:|---:|---:|---:|
| Analysis window 2017-01..2018-08 (used by Q01-Q15) | 97,910 | R$ 13,449,529.68 | R$ 2,234,177.06 | R$ 15,683,706.74 |
| Whole extract (reference only) | 98,207 | R$ 13,494,400.74 | R$ 2,241,126.29 | R$ 15,735,527.03 |

Revenue definition: `SUM(order_items.price) + SUM(order_items.freight_value)` on orders
whose status is not `canceled` or `unavailable`. Payments are never summed into revenue.
