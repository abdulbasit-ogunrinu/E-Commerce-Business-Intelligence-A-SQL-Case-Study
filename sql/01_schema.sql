-- ============================================================================
--  Olist E-Commerce Business Intelligence  |  01_schema.sql
--  Target: SQLite 3.35+   (a PostgreSQL variant lives in sql/postgres/)
--
--  Design notes
--  ------------
--  * Dimension tables (customers, products, sellers, categories) use the
--    natural business keys supplied by Olist; fact tables (orders,
--    order_items, payments, reviews) use the keys Olist provides.
--  * `customers.customer_id` is NOT a person key in this dataset: Olist
--    issues a fresh customer_id for every order. The person-level key is
--    `customer_unique_id`. Both are kept, because every retention question
--    in this project must be answered on customer_unique_id.
--  * `geolocation` is aggregated to one row per ZIP prefix (raw file has
--    ~1M rows for ~19K prefixes; lat/lng = mean, city/state = mode).
--    The raw row count is preserved in the data-quality report.
--  * `reviews` keeps every raw review row (surrogate key `review_pk`)
--    because a small number of orders carry more than one review. The
--    analysis view `v_order_reviews` resolves that to one review per order
--    (most recently answered) so review data never inflates order counts.
--  * All timestamps are stored as ISO-8601 TEXT ('YYYY-MM-DD HH:MM:SS').
--    SQLite's date functions (julianday, strftime) operate on that format
--    directly, and it sorts lexicographically = chronologically.
-- ============================================================================

PRAGMA foreign_keys = ON;

DROP VIEW  IF EXISTS v_order_items;
DROP VIEW  IF EXISTS v_orders;
DROP VIEW  IF EXISTS v_order_reviews;
DROP VIEW  IF EXISTS v_customer_orders;

DROP TABLE IF EXISTS reviews;
DROP TABLE IF EXISTS payments;
DROP TABLE IF EXISTS order_items;
DROP TABLE IF EXISTS orders;
DROP TABLE IF EXISTS products;
DROP TABLE IF EXISTS sellers;
DROP TABLE IF EXISTS customers;
DROP TABLE IF EXISTS categories;
DROP TABLE IF EXISTS geolocation;

-- ---------------------------------------------------------------------------
-- geolocation : one row per 5-digit ZIP prefix (logistics reference table)
-- ---------------------------------------------------------------------------
CREATE TABLE geolocation (
    zip_code_prefix  TEXT PRIMARY KEY,
    latitude         REAL,
    longitude        REAL,
    city             TEXT,
    state            TEXT
);

-- ---------------------------------------------------------------------------
-- categories : Portuguese -> English product category mapping
-- ---------------------------------------------------------------------------
CREATE TABLE categories (
    category_name          TEXT PRIMARY KEY,
    category_name_english  TEXT NOT NULL
);

-- ---------------------------------------------------------------------------
-- customers : one row per order-scoped customer record + the person key
-- ---------------------------------------------------------------------------
CREATE TABLE customers (
    customer_id        TEXT PRIMARY KEY,
    customer_unique_id TEXT NOT NULL,
    zip_code_prefix    TEXT,
    city               TEXT,
    state              TEXT,
    FOREIGN KEY (zip_code_prefix) REFERENCES geolocation (zip_code_prefix)
);

-- ---------------------------------------------------------------------------
-- sellers
-- ---------------------------------------------------------------------------
CREATE TABLE sellers (
    seller_id       TEXT PRIMARY KEY,
    zip_code_prefix TEXT,
    city            TEXT,
    state           TEXT,
    FOREIGN KEY (zip_code_prefix) REFERENCES geolocation (zip_code_prefix)
);

-- ---------------------------------------------------------------------------
-- products
-- ---------------------------------------------------------------------------
CREATE TABLE products (
    product_id          TEXT PRIMARY KEY,
    category_name       TEXT,
    name_length         INTEGER,
    description_length  INTEGER,
    photos_qty          INTEGER,
    weight_g            INTEGER,
    length_cm           INTEGER,
    height_cm           INTEGER,
    width_cm            INTEGER,
    FOREIGN KEY (category_name) REFERENCES categories (category_name)
);

-- ---------------------------------------------------------------------------
-- orders : one row per order, with the full delivery timeline
-- ---------------------------------------------------------------------------
CREATE TABLE orders (
    order_id               TEXT PRIMARY KEY,
    customer_id            TEXT NOT NULL,
    order_status           TEXT NOT NULL,
    purchase_ts            TEXT NOT NULL,
    approved_ts            TEXT,
    delivered_carrier_ts   TEXT,
    delivered_customer_ts  TEXT,
    estimated_delivery_ts  TEXT,
    FOREIGN KEY (customer_id) REFERENCES customers (customer_id),
    CHECK (order_status IN ('approved', 'canceled', 'created', 'delivered',
                            'invoiced', 'processing', 'shipped', 'unavailable'))
);

-- ---------------------------------------------------------------------------
-- order_items : grain = one line item (order_id, order_item_id)
-- ---------------------------------------------------------------------------
CREATE TABLE order_items (
    order_id           TEXT    NOT NULL,
    order_item_id      INTEGER NOT NULL,
    product_id         TEXT    NOT NULL,
    seller_id          TEXT    NOT NULL,
    shipping_limit_ts  TEXT,
    price              REAL    NOT NULL CHECK (price >= 0),
    freight_value      REAL    NOT NULL CHECK (freight_value >= 0),
    PRIMARY KEY (order_id, order_item_id),
    FOREIGN KEY (order_id)   REFERENCES orders (order_id),
    FOREIGN KEY (product_id) REFERENCES products (product_id),
    FOREIGN KEY (seller_id)  REFERENCES sellers (seller_id)
);

-- ---------------------------------------------------------------------------
-- payments : grain = one payment instalment (order_id, payment_sequential)
-- An order may be split across several payment methods.
-- ---------------------------------------------------------------------------
CREATE TABLE payments (
    order_id             TEXT    NOT NULL,
    payment_sequential   INTEGER NOT NULL,
    payment_type         TEXT    NOT NULL,
    payment_installments INTEGER,
    payment_value        REAL    NOT NULL CHECK (payment_value >= 0),
    PRIMARY KEY (order_id, payment_sequential),
    FOREIGN KEY (order_id) REFERENCES orders (order_id)
);

-- ---------------------------------------------------------------------------
-- reviews : raw grain preserved (some orders have several review versions)
-- ---------------------------------------------------------------------------
CREATE TABLE reviews (
    review_pk            INTEGER PRIMARY KEY,
    review_id            TEXT    NOT NULL,
    order_id             TEXT    NOT NULL,
    review_score         INTEGER NOT NULL CHECK (review_score BETWEEN 1 AND 5),
    comment_title        TEXT,
    comment_message      TEXT,
    review_creation_ts   TEXT,
    review_answer_ts     TEXT,
    FOREIGN KEY (order_id) REFERENCES orders (order_id)
);

-- ---------------------------------------------------------------------------
-- Indexes for the join / filter patterns the analysis relies on
-- ---------------------------------------------------------------------------
CREATE INDEX idx_customers_unique      ON customers (customer_unique_id);
CREATE INDEX idx_customers_state       ON customers (state);
CREATE INDEX idx_orders_customer       ON orders (customer_id);
CREATE INDEX idx_orders_status         ON orders (order_status);
CREATE INDEX idx_orders_purchase       ON orders (purchase_ts);
CREATE INDEX idx_items_product         ON order_items (product_id);
CREATE INDEX idx_items_seller          ON order_items (seller_id);
CREATE INDEX idx_payments_type         ON payments (payment_type);
CREATE INDEX idx_reviews_order         ON reviews (order_id);
CREATE INDEX idx_products_category     ON products (category_name);
CREATE INDEX idx_sellers_state         ON sellers (state);
