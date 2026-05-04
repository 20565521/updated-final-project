#!/usr/bin/env python3
"""models.py — Data models and persistence for Expense Tracker."""
from __future__ import annotations

import hashlib
import json
import os
import secrets
from dataclasses import dataclass, asdict, field
from typing import List, Optional

DATA_FILE = os.path.join(os.path.dirname(__file__), "expenses.json")


# ---------------------------------------------------------------------------
# Data models
# ---------------------------------------------------------------------------

@dataclass
class User:
    username: str
    password_hash: str
    salt: str
    role: str = "viewer"  # "admin" or "viewer"

    @staticmethod
    def hash_password(password: str, salt: str) -> str:
        return hashlib.sha256((salt + password).encode()).hexdigest()

    @classmethod
    def create(cls, username: str, password: str, role: str = "viewer") -> "User":
        salt = secrets.token_hex(16)
        return cls(username=username, password_hash=cls.hash_password(password, salt), salt=salt, role=role)

    def verify_password(self, password: str) -> bool:
        return self.password_hash == self.hash_password(password, self.salt)


@dataclass
class Expense:
    id: int
    date: str
    amount: float
    category: str
    description: str = ""
    owner: str = ""  # username who created it


@dataclass
class CategoryBudget:
    category: str
    amount: float
    month: str  # YYYY-MM


@dataclass
class AppData:
    users: List[dict] = field(default_factory=list)
    expenses: List[dict] = field(default_factory=list)
    general_budget: Optional[dict] = None
    category_budgets: dict = field(default_factory=dict)


# ---------------------------------------------------------------------------
# Persistence
# ---------------------------------------------------------------------------

def _empty_data() -> dict:
    default_admin = User.create("admin", "admin123", role="admin")
    default_viewer = User.create("viewer", "viewer123", role="viewer")
    return {
        "users": [asdict(default_admin), asdict(default_viewer)],
        "expenses": [],
        "general_budget": None,
        "category_budgets": {},
    }


def load_data() -> dict:
    """Load app data from disk, migrating old formats as needed."""
    if not os.path.exists(DATA_FILE):
        data = _empty_data()
        save_data(data)
        return data

    with open(DATA_FILE, "r", encoding="utf-8") as f:
        try:
            data = json.load(f)
        except Exception:
            data = _empty_data()
            save_data(data)
            return data

    # Migrate old list-only format
    if isinstance(data, list):
        base = _empty_data()
        base["expenses"] = data
        save_data(base)
        return base

    # Ensure all keys present
    data.setdefault("users", _empty_data()["users"])
    data.setdefault("expenses", [])
    data.setdefault("general_budget", None)
    data.setdefault("category_budgets", {})
    return data


def save_data(data: dict) -> None:
    """Persist app data to disk atomically."""
    tmp = DATA_FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    os.replace(tmp, DATA_FILE)


# ---------------------------------------------------------------------------
# User operations
# ---------------------------------------------------------------------------

def get_user(data: dict, username: str) -> Optional[User]:
    for u in data.get("users", []):
        if u["username"] == username:
            return User(**u)
    return None


def authenticate(data: dict, username: str, password: str) -> Optional[User]:
    user = get_user(data, username)
    if user and user.verify_password(password):
        return user
    return None


# ---------------------------------------------------------------------------
# Expense operations
# ---------------------------------------------------------------------------

def next_id(expenses: List[dict]) -> int:
    return max((e["id"] for e in expenses), default=0) + 1


def get_expenses(data: dict, user: User) -> List[Expense]:
    """Admins see all expenses; viewers see only their own."""
    exps = [Expense(**e) for e in data.get("expenses", [])]
    if user.role == "admin":
        return exps
    return [e for e in exps if e.owner == user.username]


def add_expense(data: dict, date: str, amount: float, category: str,
                description: str, owner: str) -> Expense:
    exp = Expense(
        id=next_id(data["expenses"]),
        date=date, amount=amount, category=category,
        description=description, owner=owner,
    )
    data["expenses"].append(asdict(exp))
    save_data(data)
    return exp


def update_expense(data: dict, expense_id: int, date: str, amount: float,
                   category: str, description: str) -> bool:
    for i, e in enumerate(data["expenses"]):
        if e["id"] == expense_id:
            data["expenses"][i].update(
                date=date, amount=amount, category=category, description=description
            )
            save_data(data)
            return True
    return False


def delete_expense(data: dict, expense_id: int) -> bool:
    before = len(data["expenses"])
    data["expenses"] = [e for e in data["expenses"] if e["id"] != expense_id]
    if len(data["expenses"]) < before:
        save_data(data)
        return True
    return False


# ---------------------------------------------------------------------------
# Budget operations
# ---------------------------------------------------------------------------

def set_general_budget(data: dict, amount: float, month: str) -> None:
    data["general_budget"] = {"amount": amount, "month": month}
    save_data(data)


def set_category_budget(data: dict, category: str, amount: float, month: str) -> None:
    data.setdefault("category_budgets", {})
    data["category_budgets"][category] = {"amount": amount, "month": month}
    save_data(data)


def category_total(data: dict, category: str, month: str) -> float:
    return sum(
        e["amount"] for e in data["expenses"]
        if e["category"] == category and e["date"][:7] == month
    )


def check_budget_threshold(data: dict, expense: Expense) -> Optional[str]:
    """Return a warning string if 90%+ of category budget is reached, else None."""
    month = expense.date[:7]
    cb = data.get("category_budgets", {})
    budget_info = cb.get(expense.category)
    if not budget_info or budget_info.get("month") != month:
        return None
    budget = float(budget_info["amount"])
    total = category_total(data, expense.category, month)
    if total >= 0.9 * budget:
        return (f"Alert: {expense.category} spending is ${total:.2f}, "
                f"which is ≥90% of the ${budget:.2f} budget for {month}.")
    return None
