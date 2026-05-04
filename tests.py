#!/usr/bin/env python3
"""tests.py — Unit tests for models.py (individually testable module)."""
from __future__ import annotations

import json
import os
import tempfile
import unittest
from unittest.mock import patch

import models


def _fresh_data() -> dict:
    """Return a clean in-memory data dict without touching disk."""
    admin = models.User.create("admin", "admin123", role="admin")
    viewer = models.User.create("viewer", "viewer123", role="viewer")
    return {
        "users": [
            {"username": admin.username, "password_hash": admin.password_hash,
             "salt": admin.salt, "role": admin.role},
            {"username": viewer.username, "password_hash": viewer.password_hash,
             "salt": viewer.salt, "role": viewer.role},
        ],
        "expenses": [],
        "general_budget": None,
        "category_budgets": {},
    }


class TestUserAuth(unittest.TestCase):
    def setUp(self):
        self.data = _fresh_data()

    def test_correct_password_authenticates(self):
        user = models.authenticate(self.data, "admin", "admin123")
        self.assertIsNotNone(user)
        self.assertEqual(user.username, "admin")
        self.assertEqual(user.role, "admin")

    def test_wrong_password_fails(self):
        user = models.authenticate(self.data, "admin", "wrongpassword")
        self.assertIsNone(user)

    def test_unknown_user_fails(self):
        user = models.authenticate(self.data, "nobody", "admin123")
        self.assertIsNone(user)

    def test_viewer_role(self):
        user = models.authenticate(self.data, "viewer", "viewer123")
        self.assertIsNotNone(user)
        self.assertEqual(user.role, "viewer")

    def test_password_hash_is_not_plaintext(self):
        user = models.get_user(self.data, "admin")
        self.assertNotIn("admin123", user.password_hash)


class TestExpenseCRUD(unittest.TestCase):
    def setUp(self):
        self.data = _fresh_data()
        self.admin = models.authenticate(self.data, "admin", "admin123")
        self.viewer = models.authenticate(self.data, "viewer", "viewer123")

    def _add(self, **kwargs):
        defaults = dict(date="2025-01-15", amount=50.0, category="food",
                        description="lunch", owner="admin")
        defaults.update(kwargs)
        return models.add_expense(self.data, **defaults)

    def test_add_expense(self):
        with patch("models.save_data"):
            exp = self._add()
        self.assertEqual(exp.id, 1)
        self.assertEqual(len(self.data["expenses"]), 1)

    def test_add_multiple_ids_increment(self):
        with patch("models.save_data"):
            e1 = self._add()
            e2 = self._add()
        self.assertEqual(e2.id, e1.id + 1)

    def test_update_expense(self):
        with patch("models.save_data"):
            exp = self._add()
            result = models.update_expense(self.data, exp.id, "2025-02-01", 99.0, "transport", "taxi")
        self.assertTrue(result)
        saved = next(e for e in self.data["expenses"] if e["id"] == exp.id)
        self.assertEqual(saved["amount"], 99.0)
        self.assertEqual(saved["category"], "transport")

    def test_update_nonexistent_returns_false(self):
        with patch("models.save_data"):
            result = models.update_expense(self.data, 999, "2025-01-01", 10, "misc", "")
        self.assertFalse(result)

    def test_delete_expense(self):
        with patch("models.save_data"):
            exp = self._add()
            result = models.delete_expense(self.data, exp.id)
        self.assertTrue(result)
        self.assertEqual(len(self.data["expenses"]), 0)

    def test_delete_nonexistent_returns_false(self):
        result = models.delete_expense(self.data, 999)
        self.assertFalse(result)

    def test_admin_sees_all_expenses(self):
        with patch("models.save_data"):
            self._add(owner="admin")
            self._add(owner="viewer")
        expenses = models.get_expenses(self.data, self.admin)
        self.assertEqual(len(expenses), 2)

    def test_viewer_sees_only_own(self):
        with patch("models.save_data"):
            self._add(owner="admin")
            self._add(owner="viewer")
        expenses = models.get_expenses(self.data, self.viewer)
        self.assertEqual(len(expenses), 1)
        self.assertEqual(expenses[0].owner, "viewer")


class TestBudgets(unittest.TestCase):
    def setUp(self):
        self.data = _fresh_data()

    def test_set_general_budget(self):
        with patch("models.save_data"):
            models.set_general_budget(self.data, 500.0, "2025-01")
        self.assertEqual(self.data["general_budget"]["amount"], 500.0)

    def test_set_category_budget(self):
        with patch("models.save_data"):
            models.set_category_budget(self.data, "food", 150.0, "2025-01")
        self.assertIn("food", self.data["category_budgets"])

    def test_category_total(self):
        with patch("models.save_data"):
            models.add_expense(self.data, "2025-01-10", 30.0, "food", "", "admin")
            models.add_expense(self.data, "2025-01-15", 20.0, "food", "", "admin")
            models.add_expense(self.data, "2025-01-20", 10.0, "misc", "", "admin")
        total = models.category_total(self.data, "food", "2025-01")
        self.assertAlmostEqual(total, 50.0)

    def test_budget_threshold_alert(self):
        with patch("models.save_data"):
            models.set_category_budget(self.data, "food", 100.0, "2025-01")
            models.add_expense(self.data, "2025-01-10", 80.0, "food", "", "admin")
            exp = models.add_expense(self.data, "2025-01-15", 15.0, "food", "", "admin")
        warning = models.check_budget_threshold(self.data, exp)
        self.assertIsNotNone(warning)
        self.assertIn("food", warning)

    def test_no_alert_below_threshold(self):
        with patch("models.save_data"):
            models.set_category_budget(self.data, "food", 200.0, "2025-01")
            exp = models.add_expense(self.data, "2025-01-10", 10.0, "food", "", "admin")
        warning = models.check_budget_threshold(self.data, exp)
        self.assertIsNone(warning)


class TestPersistence(unittest.TestCase):
    def test_save_and_load_roundtrip(self):
        with tempfile.NamedTemporaryFile(suffix=".json", delete=False, mode="w") as f:
            tmp_path = f.name

        try:
            with patch("models.DATA_FILE", tmp_path):
                data = models.load_data()
                with patch("models.save_data", side_effect=lambda d: json.dump(d, open(tmp_path, "w"))):
                    models.add_expense(data, "2025-03-01", 42.0, "test", "roundtrip", "admin")

                with open(tmp_path) as f:
                    saved = json.load(f)

                self.assertEqual(len(saved["expenses"]), 1)
                self.assertEqual(saved["expenses"][0]["amount"], 42.0)
        finally:
            os.unlink(tmp_path)


if __name__ == "__main__":
    unittest.main(verbosity=2)
