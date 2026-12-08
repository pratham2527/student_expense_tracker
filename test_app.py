"""
Automated End-to-End Test Suite for Bumble Expense App
Tests authentication, authorization, CRUD operations, budgets, reports,
validation, 3-theme switching, and user data isolation against SQLite.
"""

import os
import tempfile
import unittest
from datetime import date

import app as expense_app


class StudentExpenseTrackerTestCase(unittest.TestCase):
    def setUp(self):
        self.db_fd, self.temp_db_path = tempfile.mkstemp(suffix=".db")
        expense_app.DATABASE_PATH = self.temp_db_path
        expense_app.app.config["TESTING"] = True
        expense_app.init_db()
        self.client = expense_app.app.test_client()

    def tearDown(self):
        os.close(self.db_fd)
        if os.path.exists(self.temp_db_path):
            os.remove(self.temp_db_path)

    def _register(self, name="Test Student", email="test@college.edu", password="Password123", college="Demo Engineering College"):
        return self.client.post(
            "/register",
            data={
                "full_name": name,
                "email": email,
                "college": college,
                "password": password,
                "confirm_password": password,
            },
            follow_redirects=True,
        )

    def _login(self, email, password):
        return self.client.post(
            "/login",
            data={"email": email, "password": password},
            follow_redirects=True,
        )

    def test_protected_routes_redirect_when_logged_out(self):
        for route in ["/dashboard", "/add-expense", "/transactions", "/budget", "/reports", "/profile"]:
            resp = self.client.get(route)
            self.assertEqual(resp.status_code, 302)
            self.assertIn("/login", resp.headers["Location"])

    def test_demo_account_login_and_dashboard_data(self):
        resp = self._login("demo@student.edu", "Student@123")
        self.assertEqual(resp.status_code, 200)
        self.assertIn(b"Aarav Sharma", resp.data)
        self.assertIn(b"Monthly Expenses", resp.data)

    def test_register_login_logout_and_duplicate_email(self):
        # Missing college name must be rejected
        missing_college_resp = self._register("No College", "nocollege@college.edu", "Secret99", college="")
        self.assertIn(b"College / University name is required", missing_college_resp.data)

        resp = self._register("Riya Verma", "riya@college.edu", "Secret99")
        self.assertEqual(resp.status_code, 200)
        self.assertIn(b"Riya Verma", resp.data)

        # Logout
        resp = self.client.get("/logout", follow_redirects=True)
        self.assertIn(b"logged out", resp.data)

        # Duplicate registration fails cleanly
        resp = self._register("Riya Again", "riya@college.edu", "Secret99")
        self.assertIn(b"already exists", resp.data)

        # Wrong password rejected
        resp = self._login("riya@college.edu", "WrongPass")
        self.assertIn(b"Invalid email or password", resp.data)

        # Correct password works
        resp = self._login("riya@college.edu", "Secret99")
        self.assertIn(b"Welcome back, Riya Verma", resp.data)

    def test_expense_crud_and_user_isolation(self):
        self._register("User One", "u1@college.edu", "Pass1234")
        today = date.today().strftime("%Y-%m-%d")

        # Invalid amount rejected
        resp = self.client.post(
            "/add-expense",
            data={
                "amount": "-50",
                "category": "Food",
                "expense_date": today,
                "description": "Invalid negative",
            },
            follow_redirects=True,
        )
        self.assertIn(b"valid positive amount", resp.data)

        # Create valid expense
        resp = self.client.post(
            "/add-expense",
            data={
                "amount": "250.50",
                "category": "Education",
                "expense_date": today,
                "description": "Computer Networks textbook",
            },
            follow_redirects=True,
        )
        self.assertEqual(resp.status_code, 200)
        self.assertIn(b"Computer Networks textbook", resp.data)
        self.assertIn(b"250.50", resp.data)

        # Fetch expense id from DB
        with expense_app.app.app_context():
            db = expense_app.get_db()
            row = db.execute(
                "SELECT id FROM expenses WHERE description = ?",
                ("Computer Networks textbook",),
            ).fetchone()
            self.assertIsNotNone(row)
            expense_id = row["id"]

        # Edit expense
        resp = self.client.post(
            f"/edit-expense/{expense_id}",
            data={
                "amount": "300.00",
                "category": "Education",
                "expense_date": today,
                "description": "CN & OS textbooks",
            },
            follow_redirects=True,
        )
        self.assertIn(b"CN &amp; OS textbooks", resp.data)
        self.assertIn(b"300.00", resp.data)

        # Switch to User Two and verify isolation
        self.client.get("/logout")
        self._register("User Two", "u2@college.edu", "Pass1234")

        resp = self.client.get("/transactions")
        self.assertNotIn(b"CN &amp; OS textbooks", resp.data)

        resp = self.client.get(f"/edit-expense/{expense_id}", follow_redirects=True)
        self.assertIn(b"access denied", resp.data)

        resp = self.client.post(f"/delete-expense/{expense_id}", follow_redirects=True)
        self.assertIn(b"access denied", resp.data)

        # Switch back to User One and delete
        self.client.get("/logout")
        self._login("u1@college.edu", "Pass1234")
        resp = self.client.post(f"/delete-expense/{expense_id}", follow_redirects=True)
        self.assertIn(b"Expense deleted successfully", resp.data)
        self.assertNotIn(b"CN &amp; OS textbooks", resp.data)

    def test_budget_management_and_exceeded_alert(self):
        self._register("Budget Tester", "budget@college.edu", "Pass1234")
        month_str = date.today().strftime("%Y-%m")
        today = date.today().strftime("%Y-%m-%d")

        # Set monthly budget to 500
        resp = self.client.post(
            "/budget",
            data={"month": month_str, "monthly_limit": "500"},
            follow_redirects=True,
        )
        self.assertIn(b"500.00", resp.data)

        # Add expense of 650 (exceeds 500)
        resp = self.client.post(
            "/add-expense",
            data={
                "amount": "650",
                "category": "Shopping",
                "expense_date": today,
                "description": "Lab kit",
            },
            follow_redirects=True,
        )
        self.assertIn(b"exceeded your monthly budget", resp.data)

        # Check budget page & dashboard show over-budget state
        budget_resp = self.client.get(f"/budget?month={month_str}")
        self.assertIn(b"Budget Exceeded", budget_resp.data)
        self.assertIn(b"130.0%", budget_resp.data)

        dash_resp = self.client.get("/dashboard")
        self.assertIn(b"Budget Exceeded!", dash_resp.data)

    def test_reports_filters_csv_export_and_profile_update(self):
        self._register("Analytics User", "analytics@college.edu", "Pass1234")
        today = date.today().strftime("%Y-%m-%d")
        month_str = date.today().strftime("%Y-%m")

        self.client.post(
            "/add-expense",
            data={
                "amount": "120",
                "category": "Food",
                "expense_date": today,
                "description": "Masala dosa",
            },
        )
        self.client.post(
            "/add-expense",
            data={
                "amount": "80",
                "category": "Transportation",
                "expense_date": today,
                "description": "Auto fare",
            },
        )

        # Reports filter by category
        resp = self.client.get(f"/reports?month={month_str}&category=Food")
        self.assertEqual(resp.status_code, 200)
        self.assertIn(b"Masala dosa", resp.data)
        self.assertNotIn(b"Auto fare", resp.data)

        # Analytics API JSON
        api_resp = self.client.get(f"/api/analytics?month={month_str}")
        self.assertEqual(api_resp.status_code, 200)
        json_data = api_resp.get_json()
        self.assertEqual(len(json_data["categories"]), 2)

        # CSV export
        csv_resp = self.client.get("/export-csv")
        self.assertEqual(csv_resp.status_code, 200)
        self.assertIn("text/csv", csv_resp.content_type)
        self.assertIn(b"Masala dosa", csv_resp.data)

        # Profile update & password change
        prof_resp = self.client.post(
            "/profile",
            data={
                "action": "update_profile",
                "full_name": "Analytics Pro",
                "college": "NIT Demo",
            },
            follow_redirects=True,
        )
        self.assertIn(b"Analytics Pro", prof_resp.data)
        self.assertIn(b"NIT Demo", prof_resp.data)

        # Default Bumblebee yellow theme & switching across black and purple
        dash_default = self.client.get("/dashboard")
        self.assertIn(b'data-theme="yellow"', dash_default.data)

        for theme_key in ("black", "purple", "yellow"):
            theme_resp = self.client.post(
                "/profile",
                data={"action": "update_theme", "theme": theme_key},
                follow_redirects=True,
            )
            self.assertEqual(theme_resp.status_code, 200)
            self.assertIn(f'data-theme="{theme_key}"'.encode(), theme_resp.data)

        pwd_resp = self.client.post(
            "/profile",
            data={
                "action": "change_password",
                "current_password": "Pass1234",
                "new_password": "NewPass999",
                "confirm_password": "NewPass999",
            },
            follow_redirects=True,
        )
        self.assertIn(b"Password updated successfully", pwd_resp.data)


if __name__ == "__main__":
    unittest.main(verbosity=2)
