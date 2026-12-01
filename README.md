# PricePal — Price Comparison Web Application

Compare product prices across **Amazon**, **Flipkart**, and **Myntra** across Electronics, Skincare, Accessories, and Footwear.

## Quick Start

1. Open terminal in this folder (`pricepal`).
2. Run:
   ```powershell
   python app.py
   ```
3. Open `http://127.0.0.1:5000` in your browser.

On first run, `app.py` automatically creates `pricepal.db` (SQLite) with `users` and `products` tables and imports all 7 CSV datasets from `our_products/common_products/`.

## Switching to MySQL (Optional)

Update `.env`:
```env
DB_BACKEND=mysql
DB_HOST=localhost
DB_PORT=3306
DB_USER=root
DB_PASSWORD=YOUR_MYSQL_PASSWORD
DB_NAME=pricepal
```
Then run `python our_products/database/insert_data.py` and `python app.py`.
