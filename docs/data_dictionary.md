# Data Dictionary

Database: `data/olist.db` (SQLite 3, built by `scripts/02_build_database.py`).
All timestamps are stored as `YYYY-MM-DD HH:MM:SS` text so that SQLite's
`date()`, `strftime()` and `julianday()` work directly and sorting is
chronological.

---

## `geolocation`

| Column | Type | Notes |
|---|---|---|
| `zip_code_prefix` | TEXT (PK) | 5-digit prefix |
| `latitude`, `longitude` | REAL | mean of all raw observations for the prefix |
| `city`, `state` | TEXT | modal value in the raw file |

The raw file has 1,000,163 rows for 19,015 prefixes with conflicting
coordinates; it is collapsed to one row per prefix. 162 prefixes that appear
only in `customers`/`sellers` were inserted with NULL coordinates to preserve
referential integrity.

## `categories`

| Column | Type | Notes |
|---|---|---|
| `category_name` | TEXT (PK) | Portuguese name from Olist |
| `category_name_english` | TEXT | translation; two categories missing from the translation file were title-cased |

## `customers`

| Column | Type | Notes |
|---|---|---|
| `customer_id` | TEXT (PK) | **order-scoped**: a new id is issued for every order |
| `customer_unique_id` | TEXT | **person-level key** — the correct grain for retention |
| `zip_code_prefix` | TEXT (FK) | |
| `city`, `state` | TEXT | lower-cased city, upper-cased state |

## `sellers`

`seller_id` (PK), `zip_code_prefix` (FK), `city`, `state`.

## `products`

| Column | Type | Notes |
|---|---|---|
| `product_id` | TEXT (PK) | |
| `category_name` | TEXT (FK) | NULL in source -> `unknown` |
| `name_length`, `description_length`, `photos_qty` | INTEGER | source misspellings `lenght` corrected |
| `weight_g`, `length_cm`, `height_cm`, `width_cm` | INTEGER | NULL when not supplied |

## `orders`

| Column | Type | Notes |
|---|---|---|
| `order_id` | TEXT (PK) | |
| `customer_id` | TEXT (FK) | |
| `order_status` | TEXT | CHECK: approved, canceled, created, delivered, invoiced, processing, shipped, unavailable |
| `purchase_ts` | TEXT | never null |
| `approved_ts` | TEXT | null for orders that were never approved |
| `delivered_carrier_ts` | TEXT | handover to the logistics partner |
| `delivered_customer_ts` | TEXT | actual delivery to the customer |
| `estimated_delivery_ts` | TEXT | the promise shown at checkout |

## `order_items`

Grain: `(order_id, order_item_id)`.

| Column | Type | Notes |
|---|---|---|
| `order_id` | TEXT (FK) | |
| `order_item_id` | INTEGER | line number within the order |
| `product_id` | TEXT (FK) | |
| `seller_id` | TEXT (FK) | |
| `shipping_limit_ts` | TEXT | date by which the seller should hand the item to the carrier |
| `price` | REAL | merchandise value, CHECK >= 0 |
| `freight_value` | REAL | freight charged on this line, CHECK >= 0 |

## `payments`

Grain: `(order_id, payment_sequential)` — an order can be split across
payment methods (e.g. voucher + credit card).

| Column | Type | Notes |
|---|---|---|
| `payment_type` | TEXT | credit_card, boleto, voucher, debit_card, not_defined |
| `payment_installments` | INTEGER | number of instalments |
| `payment_value` | REAL | amount on this payment row |

## `reviews`

| Column | Type | Notes |
|---|---|---|
| `review_pk` | INTEGER (PK) | surrogate key; `review_id` is not unique in the source |
| `review_id` | TEXT | Olist review identifier |
| `order_id` | TEXT (FK) | |
| `review_score` | INTEGER | 1..5, CHECK enforced |
| `comment_title`, `comment_message` | TEXT | Portuguese free text |
| `review_creation_ts`, `review_answer_ts` | TEXT | |

---

## Analysis views (`sql/02_views.sql`)

| View | Grain | Purpose |
|---|---|---|
| `v_order_reviews` | one row per order | keeps the latest answered review when an order has several |
| `v_orders` | one row per order | revenue, payment, delivery timing, review score and business flags; every metric is pre-aggregated so joins cannot multiply revenue |
| `v_order_items` | one line item | item-level analysis with category, seller and delivery context |
| `v_customer_orders` | one row per person (`customer_unique_id`) | order frequency, lifetime revenue, recency inputs for retention work |

### Derived columns in `v_orders`

| Column | Definition |
|---|---|
| `item_revenue` | `SUM(order_items.price)` |
| `freight_revenue` | `SUM(order_items.freight_value)` |
| `order_total` | `item_revenue + freight_revenue` |
| `payment_total` | `SUM(payments.payment_value)` (reconciliation only, never summed into revenue) |
| `is_valid_sale` | 1 when status not in (`canceled`, `unavailable`) |
| `is_delivered` | 1 when `delivered_customer_ts` is not null |
| `in_window` | 1 for purchases from 2017-01-01 to 2018-08-31 (20 complete months) |
| `delivery_days` | delivered date − purchase date |
| `handling_days` | carrier handover − purchase date |
| `transit_days` | delivered date − carrier handover date |
| `promised_days` | estimated date − purchase date |
| `delay_days` | delivered date − estimated date (positive = late) |
| `is_late` | 1 when delivered after the estimate |

---

## Definitions used in the analysis

| Term | Definition |
|---|---|
| **Revenue** | `item_revenue + freight_revenue` on orders that are not cancelled or unavailable |
| **Analysis period** | 2017-01-01 → 2018-08-31 (20 complete months; the extract's 2016 and Sep/Oct-2018 edges are partial) |
| **Customer** | a distinct `customer_unique_id`, not a `customer_id` |
| **Repeat customer** | ≥ 2 distinct valid orders inside the analysis period |
| **Late delivery** | `delivered_customer_ts > estimated_delivery_ts` |
| **Delivered order** | `delivered_customer_ts IS NOT NULL` |
| **Revenue at risk** | item + freight value of cancelled/unavailable orders |
