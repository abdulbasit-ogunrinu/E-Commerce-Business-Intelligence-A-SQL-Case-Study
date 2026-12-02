# Entity Relationship Diagram

Source of truth: `sql/01_schema.sql`. Paste `docs/erd.dbml` into
[dbdiagram.io](https://dbdiagram.io) to get a printable diagram.

```mermaid
erDiagram
    GEOLOCATION ||--o{ CUSTOMERS : "zip_code_prefix"
    GEOLOCATION ||--o{ SELLERS   : "zip_code_prefix"
    CATEGORIES  ||--o{ PRODUCTS  : "category_name"
    CUSTOMERS   ||--o{ ORDERS    : "places"
    ORDERS      ||--o{ ORDER_ITEMS : "contains"
    PRODUCTS    ||--o{ ORDER_ITEMS : "appears in"
    SELLERS     ||--o{ ORDER_ITEMS : "fulfils"
    ORDERS      ||--o{ PAYMENTS  : "paid by"
    ORDERS      ||--o{ REVIEWS   : "reviewed by"

    GEOLOCATION {
        varchar zip_code_prefix PK
        float   latitude
        float   longitude
        varchar city
        varchar state
    }
    CATEGORIES {
        varchar category_name PK
        varchar category_name_english
    }
    CUSTOMERS {
        varchar customer_id PK "order-scoped, not a person key"
        varchar customer_unique_id "person key"
        varchar zip_code_prefix FK
        varchar city
        varchar state
    }
    SELLERS {
        varchar seller_id PK
        varchar zip_code_prefix FK
        varchar city
        varchar state
    }
    PRODUCTS {
        varchar product_id PK
        varchar category_name FK
        int     weight_g
        int     photos_qty
    }
    ORDERS {
        varchar order_id PK
        varchar customer_id FK
        varchar order_status
        varchar purchase_ts
        varchar estimated_delivery_ts
        varchar delivered_customer_ts
    }
    ORDER_ITEMS {
        varchar order_id PK,FK
        int     order_item_id PK
        varchar product_id FK
        varchar seller_id FK
        real    price
        real    freight_value
    }
    PAYMENTS {
        varchar order_id PK,FK
        int     payment_sequential PK
        varchar payment_type
        real    payment_value
    }
    REVIEWS {
        int     review_pk PK
        varchar review_id
        varchar order_id FK
        int     review_score
    }
```

## Grain of each table

| Table | One row = | Rows loaded |
|---|---|---:|
| geolocation | one ZIP prefix (aggregated) | 19,177 |
| categories | one product category | 74 |
| customers | one order-scoped customer record | 99,441 |
| sellers | one seller | 3,095 |
| products | one product | 32,951 |
| orders | one order | 99,441 |
| order_items | one line item in an order | 112,650 |
| payments | one payment instalment | 103,886 |
| reviews | one review row (raw grain) | 100,000 |

## Cardinalities that matter

- **One customer can place multiple orders** — but through `customer_unique_id`,
  not `customer_id` (Olist re-issues `customer_id` on every order).
- **One order can contain multiple products, sellers and payments.**
  Joining `order_items`, `payments` and `reviews` in one `SELECT` multiplies
  rows; every metric is therefore aggregated at the intended grain first
  (see `sql/02_views.sql`).
- **One order can have more than one review row.** `v_order_reviews` resolves
  this to a single, most-recently-answered review per order.
- **One product belongs to at most one category**; 610 products had no category
  in the source and are mapped to `unknown` so the foreign key is meaningful.
