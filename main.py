#!/usr/bin/env python3
"""main.py — Entry point for Expense Tracker."""
from __future__ import annotations

import tkinter as tk
from tkinter import messagebox

from models import load_data
from auth import LoginWindow
from app import ExpenseApp


def main() -> None:
    # Hidden root window used only to host the login dialog
    root = tk.Tk()
    root.withdraw()

    data = load_data()
    login = LoginWindow(root, data)

    if login.authenticated_user is None:
        # User closed the login dialog without logging in
        root.destroy()
        return

    root.destroy()

    app = ExpenseApp(user=login.authenticated_user, data=data)
    app.mainloop()


if __name__ == "__main__":
    main()
