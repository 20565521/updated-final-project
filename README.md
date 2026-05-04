# Expense Tracker

A multi-user desktop expense tracker built with Python and Tkinter.

## Project Structure

```
expense_tracker/
├── main.py      — Entry point; shows login then launches app
├── models.py    — Data models, persistence, business logic (testable independently)
├── auth.py      — Login window (authentication UI)
├── app.py       — Main application window (UI)
├── budgets.py   — Budget management dialog (UI)
├── tests.py     — Unit tests for models.py
└── expenses.json  — Auto-created on first run
```

## Running

```bash
python main.py
```

## Default Accounts

| Username | Password   | Role   | Permissions                        |
|----------|------------|--------|------------------------------------|
| admin    | admin123   | admin  | All expenses, manage budgets       |
| viewer   | viewer123  | viewer | Own expenses only, no budget admin |

## Running Tests

```bash
python tests.py
```

## Features

- **Authentication**: Hashed (SHA-256 + salt) passwords, role-based access control
- **Data persistence**: Atomic JSON saves, schema migration from old format
- **Expenses**: Add, edit, remove, sort by any column, export to CSV
- **Budgets**: General monthly budget + per-category budgets with 90% threshold alerts
- **Roles**: Admins see and manage all expenses; viewers see only their own
