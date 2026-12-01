import os
from flask import Flask, flash, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

from db import connect_to_db, init_schema
from our_products.database.insert_data import seed_products_from_csv

app = Flask(__name__)
app.secret_key = os.getenv("FLASK_SECRET_KEY", "pricepal-dev-secret-key")


@app.template_filter("inr")
def format_inr(value):
    """Format numeric price cleanly for display."""
    if value is None:
        return "N/A"
    num = float(value)
    if num.is_integer():
        return f"{int(num):,}"
    return f"{num:,.2f}"


def ensure_db_ready():
    """Ensure tables exist and products are seeded from CSVs on first run."""
    conn = connect_to_db(create_mysql_db=True)
    try:
        init_schema(conn)
        seed_products_from_csv(conn, force_reload=False)
    finally:
        conn.close()


def get_products_by_category(category, limit=None):
    """Fetch products for a given category, optionally capped by limit."""
    db = connect_to_db()
    cursor = db.cursor(dictionary=True)
    try:
        if limit is not None:
            cursor.execute(
                "SELECT * FROM products WHERE LOWER(category) = LOWER(%s) LIMIT %s",
                (category, int(limit)),
            )
        else:
            cursor.execute(
                "SELECT * FROM products WHERE LOWER(category) = LOWER(%s)",
                (category,),
            )
        return cursor.fetchall()
    finally:
        cursor.close()
        db.close()


def get_top_deals_for_category(category, limit):
    """Fetch lowest best-price products for a category safely."""
    items = [p for p in get_products_by_category(category) if p.get("best_price") is not None]
    items.sort(key=lambda x: float(x["best_price"]))
    return items[:limit]


# ---------------- AUTHENTICATION ----------------

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")

        if not username or not email or not password:
            flash("All fields are required!", "error")
            return redirect(url_for("register"))

        if password != confirm_password:
            flash("Passwords do not match!", "error")
            return redirect(url_for("register"))

        hashed_password = generate_password_hash(password)
        conn = connect_to_db()
        cursor = conn.cursor(dictionary=True)
        try:
            cursor.execute("SELECT id FROM users WHERE email = %s", (email,))
            if cursor.fetchone():
                flash("Email already registered!", "error")
                return redirect(url_for("register"))

            cursor.execute(
                "INSERT INTO users (username, email, password) VALUES (%s, %s, %s)",
                (username, email, hashed_password),
            )
            conn.commit()
            flash("Registration successful! Please log in.", "success")
            return redirect(url_for("login"))
        finally:
            cursor.close()
            conn.close()

    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        conn = connect_to_db()
        cursor = conn.cursor(dictionary=True)
        try:
            cursor.execute("SELECT * FROM users WHERE email = %s", (email,))
            user = cursor.fetchone()
        finally:
            cursor.close()
            conn.close()

        if user and check_password_hash(user["password"], password):
            session["user_id"] = user["id"]
            session["username"] = user["username"]
            session["email"] = user["email"]
            return redirect(url_for("home"))

        flash("Invalid email or password!", "error")
        return redirect(url_for("login"))

    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    return render_template("logout.html")


# ---------------- PAGES ----------------

@app.route("/")
def home():
    latest_products = (
        get_products_by_category("mobiles", limit=3)
        + get_products_by_category("moisturizer", limit=3)
        + get_products_by_category("sunscreen", limit=3)
        + get_products_by_category("sunglasses", limit=3)
    )
    return render_template("index.html", latest_products=latest_products)


@app.route("/products")
def products():
    electronics_items = get_products_by_category("mobiles", limit=4) + get_products_by_category("smartwatches", limit=4)
    skincare_items = (
        get_products_by_category("facewash", limit=2)
        + get_products_by_category("moisturizer", limit=3)
        + get_products_by_category("sunscreen", limit=3)
    )
    accessories_items = get_products_by_category("sunglasses", limit=8)
    footwear_items = get_products_by_category("shoes", limit=8)

    return render_template(
        "products.html",
        electronics=electronics_items,
        skincare=skincare_items,
        accessories=accessories_items,
        footwear=footwear_items,
    )


@app.route("/about")
def about():
    return render_template("about.html")


@app.route("/electronics")
def electronics():
    mobiles = get_products_by_category("mobiles")
    smartwatches = get_products_by_category("smartwatches")
    return render_template("electronics.html", mobiles=mobiles, smartwatches=smartwatches)


@app.route("/skincare")
def skincare():
    facewash = get_products_by_category("facewash")
    moisturizer = get_products_by_category("moisturizer")
    sunscreen = get_products_by_category("sunscreen")
    return render_template(
        "skincare.html",
        facewash=facewash,
        moisturizer=moisturizer,
        sunscreen=sunscreen,
    )


@app.route("/accessories")
def accessories():
    sunglasses = get_products_by_category("sunglasses")
    return render_template("accessories.html", sunglasses=sunglasses)


@app.route("/footwear")
def footwear():
    shoes = get_products_by_category("shoes")
    return render_template("footwear.html", shoes=shoes)


@app.route("/top_deals")
def top_deals():
    top_deals_products = (
        get_top_deals_for_category("mobiles", 2)
        + get_top_deals_for_category("smartwatches", 2)
        + get_top_deals_for_category("facewash", 2)
        + get_top_deals_for_category("moisturizer", 2)
        + get_top_deals_for_category("sunscreen", 2)
        + get_top_deals_for_category("sunglasses", 2)
        + get_top_deals_for_category("shoes", 2)
    )
    return render_template("top_deals.html", top_deals_products=top_deals_products)


@app.route("/search")
def search():
    query = request.args.get("query", "").strip()
    if not query:
        flash("Please enter a search term.", "error")
        return redirect(url_for("home"))

    db = connect_to_db()
    cursor = db.cursor(dictionary=True)
    try:
        pattern = f"%{query.lower()}%"
        cursor.execute(
            """
            SELECT * FROM products
            WHERE LOWER(product_title) LIKE %s
               OR LOWER(category) LIKE %s
            """,
            (pattern, pattern),
        )
        matched_products = cursor.fetchall()
    finally:
        cursor.close()
        db.close()

    return render_template("search_results.html", products=matched_products, query=query)


if __name__ == "__main__":
    ensure_db_ready()
    app.run(debug=True, host="127.0.0.1", port=5000)
