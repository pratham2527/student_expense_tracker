"""
Bumble Expense App - Flask Backend Application
B.Tech 5th Semester CSE Mini Project

Provides user authentication, expense CRUD operations, monthly budget tracking,
multi-theme support (Bumblebee Yellow, Stealth Black, Cyber Purple), and
financial analytics backed by SQLite.
"""

import csv
import io
import math
import os
import re
import sqlite3
from datetime import date, datetime, timedelta
from functools import wraps

from flask import (
    Flask,
    Response,
    flash,
    g,
    jsonify,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from werkzeug.security import check_password_hash, generate_password_hash

# ---------------------------------------------------------------------------
# Application Configuration
# ---------------------------------------------------------------------------

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
DATABASE_PATH = os.path.join(BASE_DIR, "database.db")

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get(
    "FLASK_SECRET_KEY", "student-expense-tracker-dev-secret-key-2026"
)

CATEGORIES = [
    "Food",
    "Transportation",
    "Education",
    "Shopping",
    "Entertainment",
    "Accommodation",
    "Healthcare",
    "Other",
]

CATEGORY_META = {
    "Food": {"icon": "bi-cup-hot-fill", "color": "#4f46e5"},
    "Transportation": {"icon": "bi-bus-front-fill", "color": "#2563eb"},
    "Education": {"icon": "bi-book-fill", "color": "#7c3aed"},
    "Shopping": {"icon": "bi-bag-fill", "color": "#0ea5e9"},
    "Entertainment": {"icon": "bi-controller", "color": "#ec4899"},
    "Accommodation": {"icon": "bi-house-door-fill", "color": "#10b981"},
    "Healthcare": {"icon": "bi-heart-pulse-fill", "color": "#ef4444"},
    "Other": {"icon": "bi-grid-fill", "color": "#64748b"},
}

APP_NAME = "Bumble Expense App"
CURRENCY_SYMBOL = "₹"
THEME_OPTIONS = ["yellow", "black", "purple"]
THEME_META = {
    "yellow": {
        "name": "Bumblebee Yellow",
        "subtitle": "Transformers Bumblebee gold & carbon black",
        "swatch": "linear-gradient(135deg, #facc15 0%, #eab308 65%, #111827 100%)",
    },
    "black": {
        "name": "Stealth Black",
        "subtitle": "Dark obsidian mode with Bumblebee gold highlights",
        "swatch": "linear-gradient(135deg, #0b0d12 0%, #1f2937 65%, #facc15 100%)",
    },
    "purple": {
        "name": "Cyber Purple",
        "subtitle": "Royal violet & indigo gradient theme",
        "swatch": "linear-gradient(135deg, #6d28d9 0%, #7c3aed 60%, #4f46e5 100%)",
    },
}
EMAIL_REGEX = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


# ---------------------------------------------------------------------------
# Database Helpers & Initialization
# ---------------------------------------------------------------------------


def get_db():
    """Return a per-request SQLite connection with Row factory and FK support."""
    if "db" not in g:
        conn = sqlite3.connect(DATABASE_PATH)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        g.db = conn
    return g.db


@app.teardown_appcontext
def close_db(exception=None):
    """Close the database connection at the end of the request."""
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    """Create database tables if they do not exist and seed demo data once."""
    conn = sqlite3.connect(DATABASE_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    cursor = conn.cursor()

    cursor.executescript(
        """
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            full_name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            college TEXT NOT NULL,
            theme TEXT NOT NULL DEFAULT 'yellow',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS expenses (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            amount REAL NOT NULL CHECK(amount > 0),
            category TEXT NOT NULL,
            expense_date TEXT NOT NULL,
            description TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS budgets (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            month TEXT NOT NULL,
            monthly_limit REAL NOT NULL CHECK(monthly_limit >= 0),
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(user_id, month),
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
        );

        CREATE INDEX IF NOT EXISTS idx_expenses_user_date
            ON expenses(user_id, expense_date);
        CREATE INDEX IF NOT EXISTS idx_budgets_user_month
            ON budgets(user_id, month);
        """
    )

    # Migrate existing database if legacy columns exist or theme column is missing
    user_cols = {row["name"] for row in cursor.execute("PRAGMA table_info(users)").fetchall()}
    for legacy_col in ("semester", "currency_symbol"):
        if legacy_col in user_cols:
            cursor.execute(f"ALTER TABLE users DROP COLUMN {legacy_col}")
    if "theme" not in user_cols:
        cursor.execute("ALTER TABLE users ADD COLUMN theme TEXT NOT NULL DEFAULT 'yellow'")

    # Seed one demo student account only when the database has no users yet
    user_count = cursor.execute("SELECT COUNT(*) FROM users").fetchone()[0]
    if user_count == 0:
        _seed_demo_account(cursor)

    conn.commit()
    conn.close()


def _seed_demo_account(cursor):
    """Populate a realistic demo student account for quick evaluation."""
    demo_hash = generate_password_hash("Student@123")
    cursor.execute(
        """
        INSERT INTO users (full_name, email, password_hash, college)
        VALUES (?, ?, ?, ?)
        """,
        (
            "Aarav Sharma",
            "demo@student.edu",
            demo_hash,
            "Institute of Engineering & Technology",
        ),
    )
    demo_user_id = cursor.lastrowid

    today = date.today()
    current_month = today.strftime("%Y-%m")
    prev_month_date = today.replace(day=1) - timedelta(days=1)
    prev_month = prev_month_date.strftime("%Y-%m")
    prev2_month = (prev_month_date.replace(day=1) - timedelta(days=1)).strftime("%Y-%m")

    cursor.execute(
        "INSERT INTO budgets (user_id, month, monthly_limit) VALUES (?, ?, ?)",
        (demo_user_id, current_month, 12000.0),
    )
    cursor.execute(
        "INSERT INTO budgets (user_id, month, monthly_limit) VALUES (?, ?, ?)",
        (demo_user_id, prev_month, 11000.0),
    )

    sample_expenses = [
        (140.0, "Food", today.strftime("%Y-%m-%d"), "Campus canteen lunch & coffee"),
        (45.0, "Transportation", today.strftime("%Y-%m-%d"), "Metro fare to college"),
        (
            320.0,
            "Education",
            max(today.replace(day=1), today - timedelta(days=2)).strftime("%Y-%m-%d"),
            "Operating Systems printed notes & lab manual",
        ),
        (
            4500.0,
            "Accommodation",
            today.replace(day=1).strftime("%Y-%m-%d"),
            "Hostel mess & room maintenance share",
        ),
        (
            680.0,
            "Food",
            max(today.replace(day=1), today - timedelta(days=3)).strftime("%Y-%m-%d"),
            "Weekly groceries and snacks",
        ),
        (
            899.0,
            "Shopping",
            max(today.replace(day=1), today - timedelta(days=4)).strftime("%Y-%m-%d"),
            "USB-C hub for laptop",
        ),
        (
            299.0,
            "Entertainment",
            max(today.replace(day=1), today - timedelta(days=5)).strftime("%Y-%m-%d"),
            "Movie ticket with friends",
        ),
        (
            240.0,
            "Healthcare",
            max(today.replace(day=1), today - timedelta(days=6)).strftime("%Y-%m-%d"),
            "Pharmacy vitamins & first-aid",
        ),
        (
            180.0,
            "Other",
            max(today.replace(day=1), today - timedelta(days=1)).strftime("%Y-%m-%d"),
            "College club registration fee",
        ),
        (4500.0, "Accommodation", f"{prev_month}-02", "Hostel monthly fee"),
        (2450.0, "Food", f"{prev_month}-10", "Monthly tiffin and cafe meals"),
        (1200.0, "Education", f"{prev_month}-14", "Reference textbook & online course"),
        (850.0, "Transportation", f"{prev_month}-18", "Bus pass renewal"),
        (650.0, "Shopping", f"{prev_month}-22", "Backpack rain cover & stationery"),
        (4500.0, "Accommodation", f"{prev2_month}-03", "Hostel monthly fee"),
        (2100.0, "Food", f"{prev2_month}-11", "Meals & dining out"),
        (950.0, "Transportation", f"{prev2_month}-15", "Metro & auto commute"),
        (780.0, "Entertainment", f"{prev2_month}-20", "Tech fest & concert pass"),
    ]

    cursor.executemany(
        """
        INSERT INTO expenses (user_id, amount, category, expense_date, description)
        VALUES (?, ?, ?, ?, ?)
        """,
        [(demo_user_id, amt, cat, dt, desc) for amt, cat, dt, desc in sample_expenses],
    )


# ---------------------------------------------------------------------------
# Authentication & Request Context Helpers
# ---------------------------------------------------------------------------


def login_required(view):
    """Redirect unauthenticated visitors to the login page."""

    @wraps(view)
    def wrapped_view(*args, **kwargs):
        if g.user is None:
            flash("Please log in to access your expense tracker.", "warning")
            return redirect(url_for("login"))
        return view(*args, **kwargs)

    return wrapped_view


@app.before_request
def load_logged_in_user():
    """Load the logged-in user record before every request."""
    user_id = session.get("user_id")
    if user_id is None:
        g.user = None
    else:
        db = get_db()
        g.user = db.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
        if g.user is None:
            session.clear()


@app.context_processor
def inject_template_globals():
    """Make shared constants and active user theme available in all templates."""
    active_theme = "yellow"
    if g.user is not None and "theme" in g.user.keys() and g.user["theme"] in THEME_OPTIONS:
        active_theme = g.user["theme"]

    return {
        "app_name": APP_NAME,
        "categories": CATEGORIES,
        "category_meta": CATEGORY_META,
        "currency_symbol": CURRENCY_SYMBOL,
        "active_theme": active_theme,
        "theme_options": THEME_OPTIONS,
        "theme_meta": THEME_META,
        "current_year": date.today().year,
        "current_month_str": date.today().strftime("%Y-%m"),
        "today_str": date.today().strftime("%Y-%m-%d"),
    }


# ---------------------------------------------------------------------------
# Validation & Query Helpers
# ---------------------------------------------------------------------------


def parse_positive_amount(raw_value):
    """Validate and parse a strictly positive finite float rounded to 2 decimals."""
    try:
        amount = float(raw_value)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(amount) or amount <= 0 or amount > 10_000_000:
        return None
    return round(amount, 2)


def parse_non_negative_amount(raw_value):
    """Validate and parse a non-negative finite float rounded to 2 decimals."""
    try:
        amount = float(raw_value)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(amount) or amount < 0 or amount > 10_000_000:
        return None
    return round(amount, 2)


def is_valid_date(date_str):
    """Check whether date_str matches YYYY-MM-DD."""
    try:
        datetime.strptime(date_str, "%Y-%m-%d")
        return True
    except (TypeError, ValueError):
        return False


def is_valid_month(month_str):
    """Check whether month_str matches YYYY-MM."""
    try:
        datetime.strptime(month_str, "%Y-%m")
        return True
    except (TypeError, ValueError):
        return False


def get_budget_summary(db, user_id, month_str):
    """Compute budget limit, total spent, remaining balance, and status for a month."""
    budget_row = db.execute(
        "SELECT monthly_limit FROM budgets WHERE user_id = ? AND month = ?",
        (user_id, month_str),
    ).fetchone()
    monthly_limit = float(budget_row["monthly_limit"]) if budget_row else 0.0

    spent_row = db.execute(
        """
        SELECT COALESCE(SUM(amount), 0) AS total_spent
        FROM expenses
        WHERE user_id = ? AND strftime('%Y-%m', expense_date) = ?
        """,
        (user_id, month_str),
    ).fetchone()
    total_spent = float(spent_row["total_spent"])

    remaining = round(monthly_limit - total_spent, 2)
    if monthly_limit > 0:
        utilization = round((total_spent / monthly_limit) * 100, 1)
    else:
        utilization = 0.0

    if monthly_limit <= 0:
        status = "unset"
    elif total_spent > monthly_limit:
        status = "exceeded"
    elif utilization >= 80:
        status = "warning"
    else:
        status = "healthy"

    return {
        "has_budget": budget_row is not None and monthly_limit > 0,
        "monthly_limit": monthly_limit,
        "total_spent": round(total_spent, 2),
        "remaining": remaining,
        "utilization": utilization,
        "status": status,
    }


def get_recent_month_keys(num_months=6, anchor_month=None):
    """Return the last `num_months` YYYY-MM strings in chronological order."""
    if anchor_month and is_valid_month(anchor_month):
        year, month = map(int, anchor_month.split("-"))
    else:
        today = date.today()
        year, month = today.year, today.month

    months = []
    for _ in range(num_months):
        months.append(f"{year:04d}-{month:02d}")
        month -= 1
        if month == 0:
            month = 12
            year -= 1
    months.reverse()
    return months


def format_month_label(month_str):
    """Convert YYYY-MM into a human-friendly label like 'Dec 2026'."""
    try:
        return datetime.strptime(month_str, "%Y-%m").strftime("%b %Y")
    except ValueError:
        return month_str


# ---------------------------------------------------------------------------
# Public & Authentication Routes
# ---------------------------------------------------------------------------


@app.route("/")
def index():
    """Route visitors to dashboard if logged in, otherwise login page."""
    if g.user is not None:
        return redirect(url_for("dashboard"))
    return redirect(url_for("login"))


@app.route("/register", methods=["GET", "POST"])
def register():
    """Register a new student account with hashed password."""
    if g.user is not None:
        return redirect(url_for("dashboard"))

    if request.method == "POST":
        full_name = request.form.get("full_name", "").strip()
        email = request.form.get("email", "").strip().lower()
        college = request.form.get("college", "").strip()
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")

        errors = []
        if len(full_name) < 2 or len(full_name) > 80:
            errors.append("Full name must be between 2 and 80 characters.")
        if not EMAIL_REGEX.match(email):
            errors.append("Please enter a valid email address.")
        if len(college) < 2 or len(college) > 120:
            errors.append("College / University name is required (2 to 120 characters).")
        if len(password) < 6:
            errors.append("Password must be at least 6 characters long.")
        if password != confirm_password:
            errors.append("Passwords do not match.")

        db = get_db()
        if not errors:
            existing = db.execute(
                "SELECT id FROM users WHERE email = ?", (email,)
            ).fetchone()
            if existing is not None:
                errors.append("An account with this email already exists.")

        if errors:
            for err in errors:
                flash(err, "danger")
            return render_template(
                "register.html",
                form_data={
                    "full_name": full_name,
                    "email": email,
                    "college": college,
                },
            )

        password_hash = generate_password_hash(password)
        cursor = db.execute(
            """
            INSERT INTO users (full_name, email, password_hash, college)
            VALUES (?, ?, ?, ?)
            """,
            (full_name, email, password_hash, college),
        )
        db.commit()

        session.clear()
        session["user_id"] = cursor.lastrowid
        flash(f"Welcome, {full_name}! Your student account has been created.", "success")
        return redirect(url_for("dashboard"))

    return render_template("register.html", form_data={})


@app.route("/login", methods=["GET", "POST"])
def login():
    """Authenticate an existing student user."""
    if g.user is not None:
        return redirect(url_for("dashboard"))

    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        db = get_db()
        user = db.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()

        if user is None or not check_password_hash(user["password_hash"], password):
            flash("Invalid email or password. Please try again.", "danger")
            return render_template("login.html", email=email)

        session.clear()
        session["user_id"] = user["id"]
        flash(f"Welcome back, {user['full_name']}!", "success")
        return redirect(url_for("dashboard"))

    return render_template("login.html", email="")


@app.route("/logout", methods=["POST", "GET"])
def logout():
    """Log out the current user and clear session data."""
    session.clear()
    flash("You have been logged out securely.", "info")
    return redirect(url_for("login"))


# ---------------------------------------------------------------------------
# Dashboard Route
# ---------------------------------------------------------------------------


@app.route("/dashboard")
@login_required
def dashboard():
    """Main financial overview with summary cards, recent expenses, and charts."""
    db = get_db()
    user_id = g.user["id"]
    today_str = date.today().strftime("%Y-%m-%d")
    current_month = date.today().strftime("%Y-%m")

    budget_summary = get_budget_summary(db, user_id, current_month)

    today_row = db.execute(
        """
        SELECT COALESCE(SUM(amount), 0) AS total_today
        FROM expenses
        WHERE user_id = ? AND expense_date = ?
        """,
        (user_id, today_str),
    ).fetchone()
    total_today = round(float(today_row["total_today"]), 2)

    recent_expenses = db.execute(
        """
        SELECT *
        FROM expenses
        WHERE user_id = ?
        ORDER BY expense_date DESC, id DESC
        LIMIT 6
        """,
        (user_id,),
    ).fetchall()

    category_rows = db.execute(
        """
        SELECT category, COALESCE(SUM(amount), 0) AS total, COUNT(*) AS tx_count
        FROM expenses
        WHERE user_id = ? AND strftime('%Y-%m', expense_date) = ?
        GROUP BY category
        ORDER BY total DESC
        """,
        (user_id, current_month),
    ).fetchall()

    category_labels = [row["category"] for row in category_rows]
    category_totals = [round(float(row["total"]), 2) for row in category_rows]
    category_colors = [
        CATEGORY_META.get(cat, CATEGORY_META["Other"])["color"]
        for cat in category_labels
    ]

    # Last 6 months trend for quick dashboard bar chart
    month_keys = get_recent_month_keys(6, current_month)
    monthly_rows = db.execute(
        """
        SELECT strftime('%Y-%m', expense_date) AS ym, COALESCE(SUM(amount), 0) AS total
        FROM expenses
        WHERE user_id = ? AND strftime('%Y-%m', expense_date) >= ?
        GROUP BY ym
        """,
        (user_id, month_keys[0]),
    ).fetchall()
    monthly_map = {row["ym"]: round(float(row["total"]), 2) for row in monthly_rows}
    trend_labels = [format_month_label(m) for m in month_keys]
    trend_totals = [monthly_map.get(m, 0.0) for m in month_keys]

    return render_template(
        "dashboard.html",
        active_page="dashboard",
        budget_summary=budget_summary,
        total_today=total_today,
        recent_expenses=recent_expenses,
        category_rows=category_rows,
        chart_data={
            "category_labels": category_labels,
            "category_totals": category_totals,
            "category_colors": category_colors,
            "trend_labels": trend_labels,
            "trend_totals": trend_totals,
        },
        current_month_label=format_month_label(current_month),
    )


# ---------------------------------------------------------------------------
# Expense Management Routes (Create, Read, Update, Delete)
# ---------------------------------------------------------------------------


def _validate_expense_form(form):
    """Validate add/edit expense form inputs and return (cleaned_data, errors)."""
    amount = parse_positive_amount(form.get("amount"))
    category = form.get("category", "").strip()
    expense_date = form.get("expense_date", "").strip()
    description = form.get("description", "").strip()

    errors = []
    if amount is None:
        errors.append("Please enter a valid positive amount (greater than 0).")
    if category not in CATEGORIES:
        errors.append("Please select a valid expense category.")
    if not is_valid_date(expense_date):
        errors.append("Please choose a valid transaction date.")
    if not description or len(description) > 200:
        errors.append("Description is required (1 to 200 characters).")

    return {
        "amount": amount,
        "category": category,
        "expense_date": expense_date,
        "description": description,
    }, errors


@app.route("/add-expense", methods=["GET", "POST"])
@login_required
def add_expense():
    """Add a new expense record for the logged-in user."""
    if request.method == "POST":
        cleaned, errors = _validate_expense_form(request.form)
        if errors:
            for err in errors:
                flash(err, "danger")
            return render_template(
                "add_expense.html",
                active_page="add_expense",
                mode="add",
                expense=request.form,
            )

        db = get_db()
        db.execute(
            """
            INSERT INTO expenses (user_id, amount, category, expense_date, description)
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                g.user["id"],
                cleaned["amount"],
                cleaned["category"],
                cleaned["expense_date"],
                cleaned["description"],
            ),
        )
        db.commit()

        # Check if this expense pushed the month's spending over budget
        expense_month = cleaned["expense_date"][:7]
        summary = get_budget_summary(db, g.user["id"], expense_month)
        if summary["status"] == "exceeded":
            flash(
                f"Expense added! Alert: Your spending for {format_month_label(expense_month)} "
                f"has exceeded your monthly budget.",
                "warning",
            )
        else:
            flash("Expense added successfully!", "success")
        return redirect(url_for("transactions"))

    return render_template(
        "add_expense.html",
        active_page="add_expense",
        mode="add",
        expense={"expense_date": date.today().strftime("%Y-%m-%d")},
    )


@app.route("/edit-expense/<int:expense_id>", methods=["GET", "POST"])
@login_required
def edit_expense(expense_id):
    """Edit an existing expense owned by the logged-in user."""
    db = get_db()
    expense = db.execute(
        "SELECT * FROM expenses WHERE id = ? AND user_id = ?",
        (expense_id, g.user["id"]),
    ).fetchone()

    if expense is None:
        flash("Expense not found or access denied.", "danger")
        return redirect(url_for("transactions"))

    if request.method == "POST":
        cleaned, errors = _validate_expense_form(request.form)
        if errors:
            for err in errors:
                flash(err, "danger")
            form_copy = dict(request.form)
            form_copy["id"] = expense_id
            return render_template(
                "add_expense.html",
                active_page="transactions",
                mode="edit",
                expense=form_copy,
            )

        db.execute(
            """
            UPDATE expenses
            SET amount = ?, category = ?, expense_date = ?, description = ?
            WHERE id = ? AND user_id = ?
            """,
            (
                cleaned["amount"],
                cleaned["category"],
                cleaned["expense_date"],
                cleaned["description"],
                expense_id,
                g.user["id"],
            ),
        )
        db.commit()
        flash("Expense updated successfully!", "success")
        return redirect(url_for("transactions"))

    return render_template(
        "add_expense.html",
        active_page="transactions",
        mode="edit",
        expense=expense,
    )


@app.route("/delete-expense/<int:expense_id>", methods=["POST"])
@login_required
def delete_expense(expense_id):
    """Delete an expense belonging to the logged-in user."""
    db = get_db()
    cursor = db.execute(
        "DELETE FROM expenses WHERE id = ? AND user_id = ?",
        (expense_id, g.user["id"]),
    )
    db.commit()

    if cursor.rowcount == 0:
        flash("Expense not found or access denied.", "danger")
    else:
        flash("Expense deleted successfully.", "info")

    next_url = request.form.get("next") or url_for("transactions")
    if not next_url.startswith("/"):
        next_url = url_for("transactions")
    return redirect(next_url)


@app.route("/transactions")
@login_required
def transactions():
    """Display full transaction history with search, date, and category filters."""
    db = get_db()
    user_id = g.user["id"]

    selected_category = request.args.get("category", "").strip()
    start_date = request.args.get("start_date", "").strip()
    end_date = request.args.get("end_date", "").strip()
    search_query = request.args.get("q", "").strip()
    sort_by = request.args.get("sort", "date_desc").strip()

    where_clauses = ["user_id = ?"]
    params = [user_id]

    if selected_category in CATEGORIES:
        where_clauses.append("category = ?")
        params.append(selected_category)
    else:
        selected_category = ""

    if start_date and is_valid_date(start_date):
        where_clauses.append("expense_date >= ?")
        params.append(start_date)
    else:
        start_date = ""

    if end_date and is_valid_date(end_date):
        where_clauses.append("expense_date <= ?")
        params.append(end_date)
    else:
        end_date = ""

    if search_query:
        where_clauses.append("(description LIKE ? OR category LIKE ?)")
        like_term = f"%{search_query}%"
        params.extend([like_term, like_term])

    sort_map = {
        "date_desc": "expense_date DESC, id DESC",
        "date_asc": "expense_date ASC, id ASC",
        "amount_desc": "amount DESC, expense_date DESC",
        "amount_asc": "amount ASC, expense_date DESC",
    }
    order_sql = sort_map.get(sort_by, sort_map["date_desc"])
    if sort_by not in sort_map:
        sort_by = "date_desc"

    where_sql = " AND ".join(where_clauses)
    expenses = db.execute(
        f"SELECT * FROM expenses WHERE {where_sql} ORDER BY {order_sql}",
        params,
    ).fetchall()

    total_filtered = round(sum(float(row["amount"]) for row in expenses), 2)

    return render_template(
        "transactions.html",
        active_page="transactions",
        expenses=expenses,
        total_filtered=total_filtered,
        filters={
            "category": selected_category,
            "start_date": start_date,
            "end_date": end_date,
            "q": search_query,
            "sort": sort_by,
        },
    )


@app.route("/export-csv")
@login_required
def export_csv():
    """Export the logged-in user's (optionally filtered) expenses as a CSV file."""
    db = get_db()
    user_id = g.user["id"]

    selected_category = request.args.get("category", "").strip()
    start_date = request.args.get("start_date", "").strip()
    end_date = request.args.get("end_date", "").strip()
    search_query = request.args.get("q", "").strip()

    where_clauses = ["user_id = ?"]
    params = [user_id]

    if selected_category in CATEGORIES:
        where_clauses.append("category = ?")
        params.append(selected_category)
    if start_date and is_valid_date(start_date):
        where_clauses.append("expense_date >= ?")
        params.append(start_date)
    if end_date and is_valid_date(end_date):
        where_clauses.append("expense_date <= ?")
        params.append(end_date)
    if search_query:
        where_clauses.append("(description LIKE ? OR category LIKE ?)")
        like_term = f"%{search_query}%"
        params.extend([like_term, like_term])

    rows = db.execute(
        f"""
        SELECT expense_date, category, description, amount
        FROM expenses
        WHERE {' AND '.join(where_clauses)}
        ORDER BY expense_date DESC, id DESC
        """,
        params,
    ).fetchall()

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["Date", "Category", "Description", f"Amount ({CURRENCY_SYMBOL})"])
    for row in rows:
        writer.writerow([row["expense_date"], row["category"], row["description"], f"{row['amount']:.2f}"])

    filename = f"student_expenses_{date.today().strftime('%Y%m%d')}.csv"
    return Response(
        output.getvalue(),
        mimetype="text/csv",
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )


# ---------------------------------------------------------------------------
# Budget Management Route
# ---------------------------------------------------------------------------


@app.route("/budget", methods=["GET", "POST"])
@login_required
def budget():
    """Manage monthly spending budgets and view utilization progress."""
    db = get_db()
    user_id = g.user["id"]

    if request.method == "POST":
        month = request.form.get("month", "").strip()
        monthly_limit = parse_non_negative_amount(request.form.get("monthly_limit"))

        if not is_valid_month(month):
            flash("Please select a valid month.", "danger")
            return redirect(url_for("budget"))

        if monthly_limit is None or monthly_limit <= 0:
            flash("Monthly budget must be greater than 0.", "danger")
            return redirect(url_for("budget", month=month))

        db.execute(
            """
            INSERT INTO budgets (user_id, month, monthly_limit, updated_at)
            VALUES (?, ?, ?, CURRENT_TIMESTAMP)
            ON CONFLICT(user_id, month)
            DO UPDATE SET monthly_limit = excluded.monthly_limit, updated_at = CURRENT_TIMESTAMP
            """,
            (user_id, month, monthly_limit),
        )
        db.commit()
        flash(f"Budget for {format_month_label(month)} saved successfully!", "success")
        return redirect(url_for("budget", month=month))

    selected_month = request.args.get("month", date.today().strftime("%Y-%m")).strip()
    if not is_valid_month(selected_month):
        selected_month = date.today().strftime("%Y-%m")

    summary = get_budget_summary(db, user_id, selected_month)

    # Fetch category spending for the selected month
    category_breakdown = db.execute(
        """
        SELECT category, COALESCE(SUM(amount), 0) AS total
        FROM expenses
        WHERE user_id = ? AND strftime('%Y-%m', expense_date) = ?
        GROUP BY category
        ORDER BY total DESC
        """,
        (user_id, selected_month),
    ).fetchall()

    # Fetch past budget records paired with actual monthly spending
    budget_history_rows = db.execute(
        """
        SELECT b.month, b.monthly_limit,
               COALESCE((
                   SELECT SUM(e.amount)
                   FROM expenses e
                   WHERE e.user_id = b.user_id
                     AND strftime('%Y-%m', e.expense_date) = b.month
               ), 0) AS actual_spent
        FROM budgets b
        WHERE b.user_id = ?
        ORDER BY b.month DESC
        LIMIT 12
        """,
        (user_id,),
    ).fetchall()

    budget_history = []
    for row in budget_history_rows:
        limit_val = float(row["monthly_limit"])
        spent_val = float(row["actual_spent"])
        pct = round((spent_val / limit_val) * 100, 1) if limit_val > 0 else 0.0
        budget_history.append(
            {
                "month": row["month"],
                "month_label": format_month_label(row["month"]),
                "monthly_limit": limit_val,
                "actual_spent": round(spent_val, 2),
                "remaining": round(limit_val - spent_val, 2),
                "utilization": pct,
            }
        )

    return render_template(
        "budget.html",
        active_page="budget",
        selected_month=selected_month,
        selected_month_label=format_month_label(selected_month),
        summary=summary,
        category_breakdown=category_breakdown,
        budget_history=budget_history,
    )


# ---------------------------------------------------------------------------
# Reports & Analytics Routes
# ---------------------------------------------------------------------------


@app.route("/reports")
@login_required
def reports():
    """Interactive daily, monthly, and category-wise analytics with Chart.js."""
    db = get_db()
    user_id = g.user["id"]

    selected_month = request.args.get("month", date.today().strftime("%Y-%m")).strip()
    if not is_valid_month(selected_month):
        selected_month = date.today().strftime("%Y-%m")

    selected_category = request.args.get("category", "").strip()
    if selected_category not in CATEGORIES:
        selected_category = ""

    start_date = request.args.get("start_date", "").strip()
    end_date = request.args.get("end_date", "").strip()
    if start_date and not is_valid_date(start_date):
        start_date = ""
    if end_date and not is_valid_date(end_date):
        end_date = ""

    # Build filter clause for filtered report view
    where_clauses = ["user_id = ?"]
    params = [user_id]

    if start_date or end_date:
        if start_date:
            where_clauses.append("expense_date >= ?")
            params.append(start_date)
        if end_date:
            where_clauses.append("expense_date <= ?")
            params.append(end_date)
    else:
        where_clauses.append("strftime('%Y-%m', expense_date) = ?")
        params.append(selected_month)

    if selected_category:
        where_clauses.append("category = ?")
        params.append(selected_category)

    where_sql = " AND ".join(where_clauses)

    # Summary KPIs for the filtered period
    kpi_row = db.execute(
        f"""
        SELECT COALESCE(SUM(amount), 0) AS total_spent,
               COUNT(*) AS tx_count,
               COALESCE(AVG(amount), 0) AS avg_tx,
               COALESCE(MAX(amount), 0) AS max_tx
        FROM expenses
        WHERE {where_sql}
        """,
        params,
    ).fetchone()

    # Daily expense report
    daily_rows = db.execute(
        f"""
        SELECT expense_date, COALESCE(SUM(amount), 0) AS total, COUNT(*) AS tx_count
        FROM expenses
        WHERE {where_sql}
        GROUP BY expense_date
        ORDER BY expense_date ASC
        """,
        params,
    ).fetchall()

    # Category-wise breakdown (respecting date/month filter, and category if chosen)
    category_rows = db.execute(
        f"""
        SELECT category, COALESCE(SUM(amount), 0) AS total, COUNT(*) AS tx_count
        FROM expenses
        WHERE {where_sql}
        GROUP BY category
        ORDER BY total DESC
        """,
        params,
    ).fetchall()

    # Monthly expense report (last 6 months up to selected_month, optionally filtered by category)
    month_keys = get_recent_month_keys(6, selected_month)
    monthly_where = ["user_id = ?", "strftime('%Y-%m', expense_date) >= ?", "strftime('%Y-%m', expense_date) <= ?"]
    monthly_params = [user_id, month_keys[0], month_keys[-1]]
    if selected_category:
        monthly_where.append("category = ?")
        monthly_params.append(selected_category)

    monthly_rows = db.execute(
        f"""
        SELECT strftime('%Y-%m', expense_date) AS ym,
               COALESCE(SUM(amount), 0) AS total,
               COUNT(*) AS tx_count
        FROM expenses
        WHERE {' AND '.join(monthly_where)}
        GROUP BY ym
        ORDER BY ym ASC
        """,
        monthly_params,
    ).fetchall()
    monthly_map = {
        row["ym"]: {"total": round(float(row["total"]), 2), "count": row["tx_count"]}
        for row in monthly_rows
    }

    monthly_report = [
        {
            "month": ym,
            "label": format_month_label(ym),
            "total": monthly_map.get(ym, {}).get("total", 0.0),
            "count": monthly_map.get(ym, {}).get("count", 0),
        }
        for ym in month_keys
    ]

    filtered_transactions = db.execute(
        f"""
        SELECT *
        FROM expenses
        WHERE {where_sql}
        ORDER BY expense_date DESC, id DESC
        """,
        params,
    ).fetchall()

    total_spent = round(float(kpi_row["total_spent"]), 2)
    num_days = max(len(daily_rows), 1)
    daily_average = round(total_spent / num_days, 2) if kpi_row["tx_count"] > 0 else 0.0

    period_label = (
        f"{start_date or '...'} to {end_date or '...'}"
        if (start_date or end_date)
        else format_month_label(selected_month)
    )

    chart_payload = {
        "category_labels": [r["category"] for r in category_rows],
        "category_totals": [round(float(r["total"]), 2) for r in category_rows],
        "category_colors": [
            CATEGORY_META.get(r["category"], CATEGORY_META["Other"])["color"]
            for r in category_rows
        ],
        "monthly_labels": [m["label"] for m in monthly_report],
        "monthly_totals": [m["total"] for m in monthly_report],
        "daily_labels": [r["expense_date"] for r in daily_rows],
        "daily_totals": [round(float(r["total"]), 2) for r in daily_rows],
    }

    return render_template(
        "reports.html",
        active_page="reports",
        selected_month=selected_month,
        selected_category=selected_category,
        start_date=start_date,
        end_date=end_date,
        period_label=period_label,
        kpis={
            "total_spent": total_spent,
            "tx_count": kpi_row["tx_count"],
            "avg_tx": round(float(kpi_row["avg_tx"]), 2),
            "max_tx": round(float(kpi_row["max_tx"]), 2),
            "daily_average": daily_average,
        },
        daily_rows=list(reversed(daily_rows)),
        category_rows=category_rows,
        monthly_report=monthly_report,
        filtered_transactions=filtered_transactions,
        chart_payload=chart_payload,
    )


@app.route("/api/analytics")
@login_required
def api_analytics():
    """JSON endpoint returning live chart data for the current user."""
    db = get_db()
    user_id = g.user["id"]
    month = request.args.get("month", date.today().strftime("%Y-%m")).strip()
    if not is_valid_month(month):
        month = date.today().strftime("%Y-%m")

    cat_rows = db.execute(
        """
        SELECT category, COALESCE(SUM(amount), 0) AS total
        FROM expenses
        WHERE user_id = ? AND strftime('%Y-%m', expense_date) = ?
        GROUP BY category
        ORDER BY total DESC
        """,
        (user_id, month),
    ).fetchall()

    return jsonify(
        {
            "month": month,
            "budget": get_budget_summary(db, user_id, month),
            "categories": [
                {"category": r["category"], "total": round(float(r["total"]), 2)}
                for r in cat_rows
            ],
        }
    )


# ---------------------------------------------------------------------------
# Profile Route
# ---------------------------------------------------------------------------


@app.route("/profile", methods=["GET", "POST"])
@login_required
def profile():
    """View and update student profile details and password."""
    db = get_db()
    user_id = g.user["id"]

    if request.method == "POST":
        action = request.form.get("action", "update_profile")

        if action == "update_profile":
            full_name = request.form.get("full_name", "").strip()
            college = request.form.get("college", "").strip()

            if len(full_name) < 2 or len(full_name) > 80:
                flash("Full name must be between 2 and 80 characters.", "danger")
                return redirect(url_for("profile"))
            if len(college) < 2 or len(college) > 120:
                flash("College / University name is required (2 to 120 characters).", "danger")
                return redirect(url_for("profile"))

            db.execute(
                """
                UPDATE users
                SET full_name = ?, college = ?
                WHERE id = ?
                """,
                (full_name, college, user_id),
            )
            db.commit()
            flash("Profile updated successfully!", "success")
            return redirect(url_for("profile"))

        if action == "update_theme":
            selected_theme = request.form.get("theme", "yellow").strip().lower()
            if selected_theme not in THEME_OPTIONS:
                flash("Invalid theme selection.", "danger")
                return redirect(url_for("profile"))

            db.execute(
                "UPDATE users SET theme = ? WHERE id = ?",
                (selected_theme, user_id),
            )
            db.commit()
            flash(f"App theme switched to {THEME_META[selected_theme]['name']}!", "success")
            return redirect(url_for("profile"))

        if action == "change_password":
            current_password = request.form.get("current_password", "")
            new_password = request.form.get("new_password", "")
            confirm_password = request.form.get("confirm_password", "")

            if not check_password_hash(g.user["password_hash"], current_password):
                flash("Current password is incorrect.", "danger")
                return redirect(url_for("profile"))
            if len(new_password) < 6:
                flash("New password must be at least 6 characters long.", "danger")
                return redirect(url_for("profile"))
            if new_password != confirm_password:
                flash("New passwords do not match.", "danger")
                return redirect(url_for("profile"))

            db.execute(
                "UPDATE users SET password_hash = ? WHERE id = ?",
                (generate_password_hash(new_password), user_id),
            )
            db.commit()
            flash("Password updated successfully!", "success")
            return redirect(url_for("profile"))

    stats = db.execute(
        """
        SELECT COUNT(*) AS total_tx,
               COALESCE(SUM(amount), 0) AS lifetime_spent,
               MIN(expense_date) AS first_expense
        FROM expenses
        WHERE user_id = ?
        """,
        (user_id,),
    ).fetchone()

    budgets_count = db.execute(
        "SELECT COUNT(*) FROM budgets WHERE user_id = ?", (user_id,)
    ).fetchone()[0]

    return render_template(
        "profile.html",
        active_page="profile",
        stats=stats,
        budgets_count=budgets_count,
    )


# ---------------------------------------------------------------------------
# Error Handlers
# ---------------------------------------------------------------------------


@app.errorhandler(404)
def page_not_found(error):
    """Handle 404 errors cleanly."""
    flash("The requested page could not be found.", "warning")
    return redirect(url_for("dashboard" if g.user else "login")), 404


@app.errorhandler(500)
def internal_server_error(error):
    """Handle unexpected server errors cleanly."""
    return (
        render_template(
            "error.html",
            error_code=500,
            error_message="Something went wrong on the server. Please try again.",
        ),
        500,
    )


# Initialize SQLite database when module is imported or run directly
init_db()

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5050))
    app.run(host="127.0.0.1", port=port, debug=True)
