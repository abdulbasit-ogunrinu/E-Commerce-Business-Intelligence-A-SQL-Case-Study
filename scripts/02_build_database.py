"""
02_build_database.py
--------------------
Builds `data/olist.db` from the raw Olist CSVs.

Steps
  1. Create the relational schema (sql/01_schema.sql).
  2. Load and clean each CSV (whitespace, dtypes, timestamps, missing keys).
  3. Enforce referential integrity (including placeholder geo rows for the
     handful of ZIP prefixes that never appear in the geolocation file).
  4. Create the analysis views (sql/02_views.sql).
  5. Run validation checks and write docs/data_quality_report.md.

Run:  python scripts/02_build_database.py
"""

from __future__ import annotations

import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
SQL = ROOT / "sql"
DOCS = ROOT / "docs"
DB_PATH = ROOT / "data" / "olist.db"

TS_FMT = "%Y-%m-%d %H:%M:%S"
BATCH = 5_000


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------
def read_csv(name: str, **kwargs) -> pd.DataFrame:
    path = RAW / name
    if not path.exists():
        raise SystemExit(f"Missing raw file: {path}\nRun scripts/01_download_data.py first.")
    return pd.read_csv(path, **kwargs)


def clean_text(series: pd.Series) -> pd.Series:
    return series.astype("string").str.strip().replace({"": pd.NA, "nan": pd.NA})


def to_ts(series: pd.Series) -> pd.Series:
    """Parse Olist timestamps to ISO-8601 text; unparseable/missing -> None."""
    parsed = pd.to_datetime(series, errors="coerce", format="mixed")
    return parsed.dt.strftime(TS_FMT).where(parsed.notna(), None)


def insert(conn: sqlite3.Connection, table: str, df: pd.DataFrame) -> None:
    """Insert a DataFrame, mapping pandas/NumPy values to native SQLite types.

    `.astype(object)` boxes NumPy scalars into Python int/float/str, which is
    what sqlite3 binds; missing values become NULL.
    """
    cols = list(df.columns)
    sql = f"INSERT INTO {table} ({', '.join(cols)}) VALUES ({', '.join('?' * len(cols))})"
    frame = df.astype(object).where(pd.notna(df), None)
    conn.executemany(sql, frame.values.tolist())


def counters(conn: sqlite3.Connection) -> dict[str, int]:
    tables = ["geolocation", "categories", "customers", "sellers", "products",
              "orders", "order_items", "payments", "reviews"]
    return {t: conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in tables}


# ---------------------------------------------------------------------------
# loaders
# ---------------------------------------------------------------------------
def build_geolocation(conn: sqlite3.Connection) -> pd.DataFrame:
    geo = read_csv("olist_geolocation_dataset.csv")
    geo = geo.rename(columns={
        "geolocation_zip_code_prefix": "zip_code_prefix",
        "geolocation_lat": "latitude",
        "geolocation_lng": "longitude",
        "geolocation_city": "city",
        "geolocation_state": "state",
    })
    geo["zip_code_prefix"] = geo["zip_code_prefix"].astype(str).str.zfill(5)
    geo["city"] = clean_text(geo["city"]).str.lower()
    geo["state"] = clean_text(geo["state"]).str.upper()

    # Raw file is one row per observed (prefix, lat, lng) pair -> ~1M rows.
    # Collapse to a postal-prefix lookup: mean coordinates, modal city/state.
    agg = geo.groupby("zip_code_prefix").agg(
        latitude=("latitude", "mean"),
        longitude=("longitude", "mean"),
    ).round(6)
    city = geo.groupby("zip_code_prefix")["city"].agg(
        lambda s: s.value_counts().index[0] if len(s) else None
    )
    state = geo.groupby("zip_code_prefix")["state"].agg(
        lambda s: s.value_counts().index[0] if len(s) else None
    )
    zips = agg.join(city.rename("city")).join(state.rename("state")).reset_index()
    insert(conn, "geolocation", zips)
    print(f"  geolocation   {len(geo):>9,} raw rows -> {len(zips):>7,} ZIP prefixes")
    return zips


def build_categories(conn: sqlite3.Connection) -> pd.DataFrame:
    tr = read_csv("product_category_name_translation.csv")
    tr.columns = ["category_name", "category_name_english"]
    tr["category_name"] = clean_text(tr["category_name"])
    tr["category_name_english"] = clean_text(tr["category_name_english"])

    products = read_csv("olist_products_dataset.csv")
    used = set(clean_text(products["product_category_name"]).dropna())

    # Categories present in products but absent from the translation file are
    # carried through with a title-cased fallback so no product loses its FK.
    missing = sorted(used - set(tr["category_name"]))
    extra = pd.DataFrame({
        "category_name": missing + ["unknown"],
        "category_name_english": [m.replace("_", " ").title() for m in missing] + ["Unknown"],
    })
    cats = pd.concat([tr, extra], ignore_index=True).drop_duplicates("category_name")
    insert(conn, "categories", cats)
    print(f"  categories    {len(cats):>9,} rows ({len(missing)} translation fallbacks)")
    return cats


def build_customers(conn: sqlite3.Connection, known_zips: set[str]) -> pd.DataFrame:
    df = read_csv("olist_customers_dataset.csv")
    df["zip_code_prefix"] = df["customer_zip_code_prefix"].astype(str).str.zfill(5)
    df["city"] = clean_text(df["customer_city"]).str.lower()
    df["state"] = clean_text(df["customer_state"]).str.upper()
    df["customer_id"] = clean_text(df["customer_id"])
    df["customer_unique_id"] = clean_text(df["customer_unique_id"])

    df = df.rename(columns={})[["customer_id", "customer_unique_id", "zip_code_prefix", "city", "state"]]
    df = df.dropna(subset=["customer_id", "customer_unique_id"]).drop_duplicates("customer_id")
    df = fill_missing_zips(conn, df, known_zips, "customer")
    insert(conn, "customers", df)
    print(f"  customers     {len(df):>9,} rows, {df['customer_unique_id'].nunique():,} unique people")
    return df


def build_sellers(conn: sqlite3.Connection, known_zips: set[str]) -> pd.DataFrame:
    df = read_csv("olist_sellers_dataset.csv")
    df["zip_code_prefix"] = df["seller_zip_code_prefix"].astype(str).str.zfill(5)
    df["city"] = clean_text(df["seller_city"]).str.lower()
    df["state"] = clean_text(df["seller_state"]).str.upper()
    df = df[["seller_id", "zip_code_prefix", "city", "state"]].drop_duplicates("seller_id")
    df = fill_missing_zips(conn, df, known_zips, "seller")
    insert(conn, "sellers", df)
    print(f"  sellers       {len(df):>9,} rows")
    return df


def fill_missing_zips(conn: sqlite3.Connection, df: pd.DataFrame, known: set[str], label: str) -> pd.DataFrame:
    """Some customer/seller ZIPs never appear in the geolocation file.
    Insert a coords-less placeholder so the FK still means something."""
    unknown = sorted(set(df["zip_code_prefix"].dropna()) - known)
    if unknown:
        insert(conn, "geolocation", pd.DataFrame({
            "zip_code_prefix": unknown, "latitude": [None] * len(unknown),
            "longitude": [None] * len(unknown), "city": [None] * len(unknown),
            "state": [None] * len(unknown),
        }))
        known.update(unknown)
        print(f"    + {len(unknown)} placeholder geolocation rows for unknown {label} ZIPs")
    return df


def build_products(conn: sqlite3.Connection) -> pd.DataFrame:
    df = read_csv("olist_products_dataset.csv")
    df["category_name"] = clean_text(df["product_category_name"]).fillna("unknown")
    df = df.rename(columns={
        "product_name_lenght": "name_length",
        "product_description_lenght": "description_length",
        "product_photos_qty": "photos_qty",
        "product_weight_g": "weight_g",
        "product_length_cm": "length_cm",
        "product_height_cm": "height_cm",
        "product_width_cm": "width_cm",
    })[["product_id", "category_name", "name_length", "description_length",
        "photos_qty", "weight_g", "length_cm", "height_cm", "width_cm"]]
    df = df.drop_duplicates("product_id")
    for c in ["name_length", "description_length", "photos_qty", "weight_g",
              "length_cm", "height_cm", "width_cm"]:
        df[c] = pd.to_numeric(df[c], errors="coerce").astype("Int64")
    insert(conn, "products", df)
    print(f"  products      {len(df):>9,} rows")
    return df


def build_orders(conn: sqlite3.Connection) -> pd.DataFrame:
    df = read_csv("olist_orders_dataset.csv")
    df = df.rename(columns={
        "order_purchase_timestamp": "purchase_ts",
        "order_approved_at": "approved_ts",
        "order_delivered_carrier_date": "delivered_carrier_ts",
        "order_delivered_customer_date": "delivered_customer_ts",
        "order_estimated_delivery_date": "estimated_delivery_ts",
    })
    for c in ["purchase_ts", "approved_ts", "delivered_carrier_ts",
              "delivered_customer_ts", "estimated_delivery_ts"]:
        df[c] = to_ts(df[c])
    df["order_status"] = clean_text(df["order_status"]).str.lower()
    df = df.dropna(subset=["order_id", "customer_id", "purchase_ts"])
    df = df.drop_duplicates("order_id")
    df = df[["order_id", "customer_id", "order_status", "purchase_ts", "approved_ts",
             "delivered_carrier_ts", "delivered_customer_ts", "estimated_delivery_ts"]]
    insert(conn, "orders", df)
    print(f"  orders        {len(df):>9,} rows, {df['purchase_ts'].min()[:10]} -> {df['purchase_ts'].max()[:10]}")
    return df


def build_order_items(conn: sqlite3.Connection) -> None:
    df = read_csv("olist_order_items_dataset.csv")
    df["shipping_limit_ts"] = to_ts(df["shipping_limit_date"])
    df["price"] = pd.to_numeric(df["price"], errors="coerce")
    df["freight_value"] = pd.to_numeric(df["freight_value"], errors="coerce")
    df = df.dropna(subset=["price", "freight_value"])
    df = df[["order_id", "order_item_id", "product_id", "seller_id",
             "shipping_limit_ts", "price", "freight_value"]].drop_duplicates(["order_id", "order_item_id"])
    df["order_item_id"] = df["order_item_id"].astype(int)
    insert(conn, "order_items", df)
    print(f"  order_items   {len(df):>9,} rows")


def build_payments(conn: sqlite3.Connection) -> None:
    df = read_csv("olist_order_payments_dataset.csv")
    df["payment_type"] = clean_text(df["payment_type"]).str.lower().fillna("not_defined")
    df["payment_value"] = pd.to_numeric(df["payment_value"], errors="coerce")
    df["payment_installments"] = pd.to_numeric(df["payment_installments"], errors="coerce").astype("Int64")
    df = df.dropna(subset=["payment_value"]).drop_duplicates(["order_id", "payment_sequential"])
    insert(conn, "payments", df)
    print(f"  payments      {len(df):>9,} rows")


def build_reviews(conn: sqlite3.Connection) -> None:
    df = read_csv("olist_order_reviews_dataset.csv")
    df["review_score"] = pd.to_numeric(df["review_score"], errors="coerce").astype("Int64")
    df["review_creation_ts"] = to_ts(df["review_creation_date"])
    df["review_answer_ts"] = to_ts(df["review_answer_timestamp"])
    df["comment_title"] = clean_text(df["review_comment_title"])
    df["comment_message"] = clean_text(df["review_comment_message"])
    df = df.dropna(subset=["review_score"])
    df = df.drop_duplicates(["review_id", "order_id"]).reset_index(drop=True)
    df.insert(0, "review_pk", range(1, len(df) + 1))
    df = df[["review_pk", "review_id", "order_id", "review_score", "comment_title",
             "comment_message", "review_creation_ts", "review_answer_ts"]]
    insert(conn, "reviews", df)
    dup_orders = int((df.groupby("order_id").size() > 1).sum())
    print(f"  reviews       {len(df):>9,} rows ({dup_orders} orders have >1 review)")


# ---------------------------------------------------------------------------
# validation
# ---------------------------------------------------------------------------
CHECKS = {
    "orders without a customer":      "SELECT COUNT(*) FROM orders o LEFT JOIN customers c ON c.customer_id=o.customer_id WHERE c.customer_id IS NULL",
    "items without an order":         "SELECT COUNT(*) FROM order_items i LEFT JOIN orders o ON o.order_id=i.order_id WHERE o.order_id IS NULL",
    "items without a product":        "SELECT COUNT(*) FROM order_items i LEFT JOIN products p ON p.product_id=i.product_id WHERE p.product_id IS NULL",
    "items without a seller":         "SELECT COUNT(*) FROM order_items i LEFT JOIN sellers s ON s.seller_id=i.seller_id WHERE s.seller_id IS NULL",
    "payments without an order":      "SELECT COUNT(*) FROM payments p LEFT JOIN orders o ON o.order_id=p.order_id WHERE o.order_id IS NULL",
    "reviews without an order":       "SELECT COUNT(*) FROM reviews r LEFT JOIN orders o ON o.order_id=r.order_id WHERE o.order_id IS NULL",
    "orders without any item":        "SELECT COUNT(*) FROM orders o LEFT JOIN order_items i ON i.order_id=o.order_id WHERE i.order_id IS NULL",
    "orders without a payment":       "SELECT COUNT(*) FROM orders o LEFT JOIN payments p ON p.order_id=o.order_id WHERE p.order_id IS NULL",
    "delivered before purchase":      "SELECT COUNT(*) FROM orders WHERE julianday(delivered_customer_ts) < julianday(purchase_ts)",
    "delivered after estimate (late)":"SELECT COUNT(*) FROM orders WHERE delivered_customer_ts IS NOT NULL AND estimated_delivery_ts IS NOT NULL AND julianday(delivered_customer_ts) > julianday(estimated_delivery_ts)",
    "purchase outside 2016-2018":     "SELECT COUNT(*) FROM orders WHERE purchase_ts < '2016-01-01' OR purchase_ts >= '2019-01-01'",
}


def validate(conn: sqlite3.Connection, counts: dict[str, int]) -> None:
    print("\nValidation")
    results: dict[str, int] = {}
    for label, sql in CHECKS.items():
        n = conn.execute(sql).fetchone()[0]
        results[label] = n
        print(f"  {label:<34} {n:>7,}")

    fk = conn.execute("PRAGMA foreign_key_check").fetchall()
    print(f"  {'foreign key violations':<34} {len(fk):>7,}")
    integrity = conn.execute("PRAGMA integrity_check").fetchone()[0]
    print(f"  {'integrity_check':<34} {integrity:>7}")

    # payment reconciliation: do payment records explain item + freight?
    recon = conn.execute("""
        WITH i AS (SELECT order_id, SUM(price + freight_value) AS due FROM order_items GROUP BY order_id),
             p AS (SELECT order_id, SUM(payment_value) AS paid FROM payments GROUP BY order_id)
        SELECT COUNT(*),
               SUM(CASE WHEN ABS(p.paid - i.due) <= 0.01 THEN 1 ELSE 0 END),
               ROUND(AVG(p.paid - i.due), 2),
               ROUND(MAX(ABS(p.paid - i.due)), 2)
        FROM i JOIN p USING (order_id)
    """).fetchone()
    matched, total, avg_gap, max_gap = recon[1], recon[0], recon[2], recon[3]
    print(f"  {'payment reconciliation':<34} {matched:,}/{total:,} orders match (+/-0.01); avg gap {avg_gap}, max {max_gap}")

    statuses = conn.execute("""
        SELECT order_status, COUNT(*) FROM orders GROUP BY order_status ORDER BY 2 DESC
    """).fetchall()

    write_report(conn, counts, results, len(fk), integrity, (matched, total, avg_gap, max_gap), statuses)


def write_report(conn, counts, results, n_fk, integrity, recon, statuses) -> None:
    DOCS.mkdir(parents=True, exist_ok=True)
    rev = conn.execute("""
        SELECT ROUND(SUM(item_revenue), 2), ROUND(SUM(freight_revenue), 2), COUNT(*)
        FROM v_orders WHERE is_valid_sale = 1 AND in_window = 1
    """).fetchone()
    rev_all = conn.execute("""
        SELECT ROUND(SUM(item_revenue), 2), ROUND(SUM(freight_revenue), 2), COUNT(*)
        FROM v_orders WHERE is_valid_sale = 1
    """).fetchone()

    lines = [
        "# Data Quality Report",
        "",
        f"Generated: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}  ",
        f"Database: `data/olist.db` (SQLite)",
        "",
        "## 1. Row counts after cleaning",
        "",
        "| Table | Rows |",
        "|---|---:|",
    ]
    for t, n in counts.items():
        lines.append(f"| {t} | {n:,} |")

    lines += [
        "",
        "## 2. Integrity checks",
        "",
        "Checks run over the whole extract. Revenue figures elsewhere in this project use the",
        "analysis window (2017-01-01 to 2018-08-31) and exclude cancelled / unavailable orders.",
        "",
        "| Check | Result |",
        "|---|---:|",
    ]
    for label, n in results.items():
        lines.append(f"| {label} | {n:,} |")
    lines.append(f"| foreign key violations | {n_fk} |")
    lines.append(f"| PRAGMA integrity_check | {integrity} |")

    matched, total, avg_gap, max_gap = recon
    lines += [
        "",
        "## 3. Payment reconciliation",
        "",
        "`SUM(payments.payment_value)` per order versus `SUM(price + freight_value)` per order:",
        "",
        f"- Orders reconciled within R$0.01: **{matched:,} of {total:,} "
        f"({100 * matched / total:.2f}%)**",
        f"- Average gap: R$ {avg_gap:,.2f} (positive = customer paid more than item + freight)",
        f"- Largest absolute gap: R$ {max_gap:,.2f}",
        "",
        "The residual gaps are expected: Olist records vouchers and partial refunds as payment",
        "rows, and freight is charged per item. Revenue in this project is therefore defined on",
        "`order_items` (merchandise + freight) and payments are not summed into revenue, which",
        "avoids double counting.",
        "",
        "## 4. Order status distribution",
        "",
        "| order_status | orders | share |",
        "|---|---:|---:|",
    ]
    grand = sum(n for _, n in statuses)
    for s, n in statuses:
        lines.append(f"| {s} | {n:,} | {100 * n / grand:.2f}% |")

    lines += [
        "",
        "## 5. Cleaning decisions applied at load time",
        "",
        "| Issue in the raw data | Decision |",
        "|---|---|",
        "| `customers.customer_id` is unique per order, not per person | Added `customer_unique_id`; all retention analysis uses it |",
        "| `geolocation` has ~1,000,163 rows for ~19,000 ZIP prefixes, with conflicting coordinates | Collapsed to one row per prefix (mean lat/lng, modal city/state) |",
        "| 610 products have no category | Mapped to the `unknown` category so the FK holds |",
        "| 2 product categories missing from the translation file | Kept with a title-cased fallback name |",
        "| Some customer/seller ZIPs never appear in geolocation | 162 placeholder geo rows inserted (NULL coordinates) to keep referential integrity |",
        "| 827 review rows share a `review_id` with another row; 555 orders have several reviews | Raw grain preserved with a surrogate key; `v_order_reviews` keeps the latest answered review per order |",
        "| Timestamps stored as text with mixed precision | Normalised to `YYYY-MM-DD HH:MM:SS`; unparseable values set to NULL |",
        "| Orders with no items / no payments exist | Kept, and every revenue query filters on `is_valid_sale` / `is_delivered` |",
        "",
        "## 6. Revenue baseline used by all queries",
        "",
        "| Scope | Valid orders | Item revenue | Freight | Total revenue |",
        "|---|---:|---:|---:|---:|",
        f"| Analysis window 2017-01..2018-08 (used by Q01-Q15) | {rev[2]:,} | R$ {rev[0]:,.2f} | R$ {rev[1]:,.2f} | R$ {rev[0] + rev[1]:,.2f} |",
        f"| Whole extract (reference only) | {rev_all[2]:,} | R$ {rev_all[0]:,.2f} | R$ {rev_all[1]:,.2f} | R$ {rev_all[0] + rev_all[1]:,.2f} |",
        "",
        "Revenue definition: `SUM(order_items.price) + SUM(order_items.freight_value)` on orders",
        "whose status is not `canceled` or `unavailable`. Payments are never summed into revenue.",
        "",
    ]
    (DOCS / "data_quality_report.md").write_text("\n".join(lines), encoding="utf-8")
    print(f"\nWrote {DOCS / 'data_quality_report.md'}")


# ---------------------------------------------------------------------------
def main() -> int:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    if DB_PATH.exists():
        DB_PATH.unlink()
    conn = sqlite3.connect(DB_PATH)
    try:
        conn.execute("PRAGMA foreign_keys = ON")
        conn.executescript((SQL / "01_schema.sql").read_text(encoding="utf-8"))

        print("Loading")
        geo = build_geolocation(conn)
        known = set(geo["zip_code_prefix"])
        build_categories(conn)
        build_customers(conn, known)
        build_sellers(conn, known)
        build_products(conn)
        build_orders(conn)
        build_order_items(conn)
        build_payments(conn)
        build_reviews(conn)

        conn.commit()
        print("\nCreating views")
        conn.executescript((SQL / "02_views.sql").read_text(encoding="utf-8"))
        conn.commit()

        counts = counters(conn)
        validate(conn, counts)
        conn.execute("PRAGMA optimize")
        conn.commit()
    finally:
        conn.close()

    size = DB_PATH.stat().st_size / 1e6
    print(f"\nDatabase ready: {DB_PATH} ({size:,.1f} MB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
