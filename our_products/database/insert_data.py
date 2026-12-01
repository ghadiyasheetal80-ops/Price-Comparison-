import os
import re
import sys
from pathlib import Path

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from db import connect_to_db, init_schema  # noqa: E402

COMMON_PRODUCTS_DIR = PROJECT_ROOT / "our_products" / "common_products"

CSV_CATEGORIES = [
    ("common_mobiles.csv", "mobiles"),
    ("common_smartwatches.csv", "smartwatches"),
    ("common_facewash.csv", "facewash"),
    ("common_moisturizer.csv", "moisturizer"),
    ("common_sunscreen.csv", "sunscreen"),
    ("common_shoes.csv", "shoes"),
    ("common_sunglasses.csv", "sunglasses"),
]


def parse_price(value):
    """Extract numeric price from strings like '₹61,400.' or NaN."""
    if pd.isna(value):
        return None
    cleaned = str(value).replace(",", "").strip()
    match = re.search(r"\d+(?:\.\d+)?", cleaned)
    if not match:
        return None
    try:
        return round(float(match.group(0)), 2)
    except ValueError:
        return None


def clean_text(value):
    """Normalize text fields and treat NaN/empty values as None."""
    if pd.isna(value):
        return None
    text = re.sub(r"\s+", " ", str(value)).strip()
    if not text or text.lower() == "nan":
        return None
    return text


def seed_products_from_csv(conn, force_reload=False):
    """Populate the products table from CSVs when empty (or when force_reload=True)."""
    cur = conn.cursor()
    cur.execute("SELECT COUNT(*) AS cnt FROM products")
    existing = cur.fetchone()["cnt"]
    if existing > 0 and not force_reload:
        cur.close()
        return 0

    if force_reload:
        cur.execute("DELETE FROM products")
        conn.commit()

    insert_sql = """
        INSERT INTO products (
            category, product_title, amazon_price, flipkart_price, myntra_price,
            best_price, amazon_url, flipkart_url, myntra_url, image_url, website
        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
    """

    total_inserted = 0
    for file_name, category in CSV_CATEGORIES:
        csv_path = COMMON_PRODUCTS_DIR / file_name
        if not csv_path.exists():
            continue

        df = pd.read_csv(csv_path).drop_duplicates()
        for _, row in df.iterrows():
            amazon_price = parse_price(row.get("Amazon Price"))
            flipkart_price = parse_price(row.get("Flipkart Price"))
            myntra_price = parse_price(row.get("Myntra Price"))

            candidates = [
                (amazon_price, "Amazon", clean_text(row.get("Amazon Title")), clean_text(row.get("Amazon Image"))),
                (flipkart_price, "Flipkart", clean_text(row.get("Flipkart Title")), clean_text(row.get("Flipkart Image"))),
                (myntra_price, "Myntra", clean_text(row.get("Myntra Title")), clean_text(row.get("Myntra Image"))),
            ]
            priced = [c for c in candidates if c[0] is not None]
            if not priced:
                continue

            best_price, best_site, best_title, best_img = min(priced, key=lambda x: x[0])
            fallback_title = next((c[2] for c in candidates if c[2]), None)
            fallback_img = next((c[3] for c in candidates if c[3]), None)
            product_title = best_title or fallback_title
            image_url = best_img or fallback_img
            if not product_title:
                continue

            cur.execute(
                insert_sql,
                (
                    category,
                    product_title,
                    amazon_price,
                    flipkart_price,
                    myntra_price,
                    best_price,
                    clean_text(row.get("Amazon URL")),
                    clean_text(row.get("Flipkart URL")),
                    clean_text(row.get("Myntra URL")),
                    image_url,
                    best_site,
                ),
            )
            total_inserted += 1

    conn.commit()
    cur.close()
    return total_inserted


def main():
    conn = connect_to_db(create_mysql_db=True)
    try:
        init_schema(conn)
        count = seed_products_from_csv(conn, force_reload=True)
        print(f"Loaded {count} products into the database ({conn.backend}).")
    finally:
        conn.close()


if __name__ == "__main__":
    main()
