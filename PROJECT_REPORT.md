# Project Documentation — Student Expense Tracker
**Course:** B.Tech 5th Semester Computer Science & Engineering (Mini Project)

---

## 1. Project Abstract

Managing limited monthly allowances and hostel/commute expenses is a daily challenge for college students. Many students rely on memory or scattered notes, leading to overspending before the end of the month and little visibility into where their money goes.

The **Student Expense Tracker** is a full-stack web application built with **Python Flask**, **SQLite**, **Bootstrap 5**, and **Chart.js** that provides students with a structured, secure, and visually intuitive platform to record daily expenses, categorize spending across eight student-focused categories, define monthly budgets, and monitor real-time utilization. Interactive pie and bar charts summarize daily, monthly, and category-wise spending patterns, while budget alerts warn users when spending approaches or exceeds their monthly limit. Each student account is protected with password hashing and strict per-user data isolation.

---

## 2. Software and Hardware Requirements

### Software Requirements
- **Operating System:** macOS (tested on macOS with Apple Silicon), Windows 10/11, or Linux
- **Programming Language:** Python 3.10+ (tested on Python 3.13.14)
- **Web Framework:** Flask 3.1.3 (with Jinja2, Werkzeug)
- **Database:** SQLite 3 (built into Python's standard `sqlite3` module)
- **Frontend Technologies:** HTML5, CSS3, JavaScript (ES6), Bootstrap 5.3.3, Bootstrap Icons 1.11.3, Chart.js 4.4.4
- **Web Browser:** Google Chrome, Safari, Firefox, or Microsoft Edge

### Hardware Requirements
- **Processor:** Dual-core CPU (Intel Core i3 / Apple M1 or higher)
- **RAM:** Minimum 4 GB (8 GB recommended)
- **Storage:** At least 100 MB free disk space for Python virtual environment, source files, and SQLite database
- **Display:** 1280×720 or higher (responsive layout also adapts to mobile screens)

---

## 3. Database Schema (SQLite — `database.db`)

Foreign keys are enforced on every connection via `PRAGMA foreign_keys = ON;`.

### Table 1: `users`
Stores registered student profiles and hashed credentials.

| Column | Type | Constraints | Description |
| :--- | :--- | :--- | :--- |
| `id` | `INTEGER` | `PRIMARY KEY AUTOINCREMENT` | Unique user identifier |
| `full_name` | `TEXT` | `NOT NULL` | Student's full name |
| `email` | `TEXT` | `UNIQUE NOT NULL` | Login email address |
| `password_hash` | `TEXT` | `NOT NULL` | Werkzeug hashed password |
| `college` | `TEXT` | `DEFAULT ''` | College or university name |
| `semester` | `TEXT` | `DEFAULT '5th Semester CSE'` | Academic semester/branch |
| `currency_symbol` | `TEXT` | `DEFAULT '₹'` | Preferred display currency (`₹`, `$`, `€`, `£`) |
| `created_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | Account creation timestamp |

### Table 2: `expenses`
Stores all individual expense transactions linked to a student.

| Column | Type | Constraints | Description |
| :--- | :--- | :--- | :--- |
| `id` | `INTEGER` | `PRIMARY KEY AUTOINCREMENT` | Unique expense identifier |
| `user_id` | `INTEGER` | `NOT NULL`, `FOREIGN KEY -> users(id) ON DELETE CASCADE` | Owner student ID |
| `amount` | `REAL` | `NOT NULL`, `CHECK(amount > 0)` | Expense amount |
| `category` | `TEXT` | `NOT NULL` | One of 8 predefined categories |
| `expense_date` | `TEXT` | `NOT NULL` | Transaction date (`YYYY-MM-DD`) |
| `description` | `TEXT` | `NOT NULL` | Expense note/description |
| `created_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | Record creation timestamp |

### Table 3: `budgets`
Stores monthly budget limits per user per month.

| Column | Type | Constraints | Description |
| :--- | :--- | :--- | :--- |
| `id` | `INTEGER` | `PRIMARY KEY AUTOINCREMENT` | Unique budget identifier |
| `user_id` | `INTEGER` | `NOT NULL`, `FOREIGN KEY -> users(id) ON DELETE CASCADE` | Owner student ID |
| `month` | `TEXT` | `NOT NULL` | Target month (`YYYY-MM`) |
| `monthly_limit` | `REAL` | `NOT NULL`, `CHECK(monthly_limit >= 0)` | Spending cap for that month |
| `updated_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | Last updated timestamp |
| *(Composite)* | `UNIQUE` | `(user_id, month)` | Ensures one budget per user per month |

**Indexes:**
- `idx_expenses_user_date` on `expenses(user_id, expense_date)`
- `idx_budgets_user_month` on `budgets(user_id, month)`

---

## 4. Data Flow Diagram (DFD) Description

### Level 0 (Context Diagram)
- **External Entity:** `Student User`
- **Central Process:** `0.0 Student Expense Tracker System`
- **Data Flows:**
  - `Student User` $\rightarrow$ Registration/Login credentials, Expense entries, Budget limits, Filter criteria, Profile updates $\rightarrow$ `0.0 System`
  - `0.0 System` $\rightarrow$ Dashboard KPIs, Charts & Reports, Transaction History, Budget Alerts, CSV Export $\rightarrow$ `Student User`

### Level 1 DFD
1. **Process 1.0 — Authentication & Profile Management:** Accepts credentials from `Student User`, validates and hashes passwords, reads/writes `D1: Users` data store, and maintains active session state.
2. **Process 2.0 — Expense Management (CRUD):** Validates amount, category, date, and description; reads/writes `D2: Expenses` scoped by `user_id`; checks `D3: Budgets` after insertion to trigger over-budget notifications.
3. **Process 3.0 — Budget Tracking:** Reads/writes monthly limits in `D3: Budgets` and aggregates monthly spending from `D2: Expenses` to compute remaining balance and utilization percentage.
4. **Process 4.0 — Reports & Analytics Engine:** Queries `D2: Expenses` with optional date range, month, and category filters; aggregates daily totals, 6-month totals, and category totals for Chart.js visualizations and CSV exports.

---

## 5. Entity-Relationship (ER) Diagram Description

- **Entities & Attributes:**
  - `USER` (`id` [PK], `full_name`, `email`, `password_hash`, `college`, `semester`, `currency_symbol`, `created_at`)
  - `EXPENSE` (`id` [PK], `user_id` [FK], `amount`, `category`, `expense_date`, `description`, `created_at`)
  - `BUDGET` (`id` [PK], `user_id` [FK], `month`, `monthly_limit`, `updated_at`)
- **Relationships & Cardinality:**
  - `USER` **logs** `EXPENSE` — **1 : N** (One student can record zero or many expenses; each expense belongs to exactly one student).
  - `USER` **sets** `BUDGET` — **1 : N** (One student can define budgets for many months, with a unique constraint on `(user_id, month)` so at most one budget exists per student per month).

---

## 6. Testing Documentation

Automated verification is implemented in `test_app.py` using Python's `unittest` framework and Flask's test client against an isolated temporary SQLite database.

| Test Case ID | Test Method | Feature Verified | Expected Result | Status |
| :--- | :--- | :--- | :--- | :--- |
| **TC-01** | `test_protected_routes_redirect_when_logged_out` | Access control on `/dashboard`, `/add-expense`, `/transactions`, `/budget`, `/reports`, `/profile` | Unauthenticated requests redirect (`302`) to `/login` | **Pass** |
| **TC-02** | `test_demo_account_login_and_dashboard_data` | Seeded demo account authentication & dashboard rendering | Demo user logs in and sees monthly summary cards | **Pass** |
| **TC-03** | `test_register_login_logout_and_duplicate_email` | Registration, duplicate email rejection, invalid login rejection, logout | Duplicate emails and wrong passwords rejected; valid flows succeed | **Pass** |
| **TC-04** | `test_expense_crud_and_user_isolation` | Add, validation (`amount <= 0`), edit, delete, and cross-user isolation | User B cannot view, edit, or delete User A's expenses | **Pass** |
| **TC-05** | `test_budget_management_and_exceeded_alert` | Setting monthly budget and exceeding it with an expense | Budget utilization (`130.0%`) and exceeded alert banner appear | **Pass** |
| **TC-06** | `test_reports_filters_csv_export_and_profile_update` | Category report filtering, `/api/analytics` JSON, CSV download, profile & password update | Filtered data, CSV stream, and updated profile/password succeed | **Pass** |
