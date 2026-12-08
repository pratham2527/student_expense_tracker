# Bumble Expense App

A full-stack B.Tech 5th Semester CSE mini project built with **Python Flask**, **SQLite**, **Bootstrap 5**, **Chart.js**, and vanilla **JavaScript** to help college students track daily expenses, manage monthly budgets, and analyze financial habits. Features a Transformers Bumblebee-inspired default yellow theme plus **Stealth Black** and **Cyber Purple** themes inside App Settings.

---

## Features

- **User Authentication:** Registration, login, logout, session protection (`@login_required`), and Werkzeug password hashing (`scrypt` / `pbkdf2`).
- **Interactive Dashboard:** Monthly expenses, today's spending, monthly budget, remaining balance, recent transactions, category progress bars, and live Chart.js charts.
- **Full Expense CRUD:** Add, edit, delete (with confirmation modal), search, filter (by category, date range, keyword), sort, and export expenses to CSV.
- **8 Expense Categories:** Food, Transportation, Education, Shopping, Entertainment, Accommodation, Healthcare, and Other.
- **Budget Management:** Set monthly spending limits, track remaining balance and utilization percentage, view warning (>= 80%) and over-budget (> 100%) alerts, and inspect monthly budget history.
- **Reports & Analytics:** Interactive category pie/doughnut chart, 6-month bar chart, daily spending chart, and filterable daily/monthly/category tables.
- **App Settings & Profile:** Switch between **Bumblebee Yellow** (default), **Stealth Black**, and **Cyber Purple** themes, update profile details (full name and mandatory college/university), and securely change password.
- **Strict User Isolation:** Every SQL query filters by `user_id` so users can only view, edit, or delete their own records.

---

## Project Structure

```text
student_expense_tracker/
├── app.py                  # Flask application, routes, validation, SQLite logic
├── database.db             # SQLite database (auto-initialized on startup)
├── requirements.txt        # Python package dependencies
├── test_app.py             # Automated unittest suite
├── README.md               # Setup and usage guide
├── PROJECT_REPORT.md       # Abstract, requirements, schema, DFD, ER, testing docs
├── templates/
│   ├── base.html           # Sidebar navigation, topbar, flash alerts, delete modal
│   ├── login.html          # Student sign-in page (includes demo fill button)
│   ├── register.html       # New student registration page
│   ├── dashboard.html      # Main financial dashboard
│   ├── add_expense.html    # Add & Edit expense form with quick category chips
│   ├── transactions.html   # Searchable, filterable transaction history + CSV export
│   ├── budget.html         # Monthly budget setter, utilization bar, history
│   ├── reports.html        # Daily, monthly, and category analytics with Chart.js
│   ├── profile.html        # Profile details, lifetime stats, password update
│   └── error.html          # Clean error fallback page
└── static/
    ├── css/
    │   └── style.css       # Custom blue-purple-white dashboard theme
    └── js/
        └── script.js       # Sidebar toggle, chips, delete modal, Chart.js helpers
```

---

## Running on macOS

1. **Open Terminal and navigate to the project directory:**
   ```bash
   cd /Users/pratham_2527/.gemini/antigravity/scratch/student_expense_tracker
   ```

2. **Create and activate a virtual environment (already created if using the included `venv`):**
   ```bash
   python3 -m venv venv
   source venv/bin/activate
   ```

3. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

4. **Run the Flask application:**
   ```bash
   python app.py
   ```
   By default the server runs on `http://127.0.0.1:5050` (port `5050` avoids macOS AirPlay Receiver conflicts on port `5000`).

5. **Open in your browser:**
   Visit [http://127.0.0.1:5050](http://127.0.0.1:5050)

   - **Demo Student Credentials:** `demo@student.edu` / `Student@123` (or click **Fill Demo** on the login page)
   - Or click **Create an account** to register a brand-new student profile.

---

## Running Automated Tests

```bash
source venv/bin/activate
python test_app.py
```

All 6 test suites verify authentication, route protection, expense CRUD, user isolation, budget alerts, report filters, CSV export, and profile updates.
