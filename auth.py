#!/usr/bin/env python3
"""auth.py — Login window for Expense Tracker."""
from __future__ import annotations

import tkinter as tk
from tkinter import ttk, messagebox
from typing import Optional

from models import authenticate, User


class LoginWindow(tk.Toplevel):
    """Modal login dialog. Sets self.authenticated_user on success."""

    def __init__(self, parent: tk.Tk, data: dict):
        super().__init__(parent)
        self.data = data
        self.authenticated_user: Optional[User] = None

        self.title("Expense Tracker — Login")
        self.resizable(False, False)
        self.grab_set()  # modal
        self.protocol("WM_DELETE_WINDOW", self._on_cancel)

        self._build_ui()
        self.update_idletasks()
        sw = self.winfo_screenwidth()
        sh = self.winfo_screenheight()
        w = self.winfo_width()
        h = self.winfo_height()
        self.geometry(f"+{(sw - w) // 2}+{(sh - h) // 2}")
        self.wait_window()

    def _build_ui(self) -> None:
        outer = ttk.Frame(self, padding=24)
        outer.pack(fill=tk.BOTH, expand=True)

        ttk.Label(outer, text="Expense Tracker", font=("", 16, "bold")).pack(pady=(0, 4))
        ttk.Label(outer, text="Sign in to continue", foreground="gray").pack(pady=(0, 16))

        form = ttk.LabelFrame(outer, text="Credentials", padding=12)
        form.pack(fill=tk.X)

        ttk.Label(form, text="Username:").grid(row=0, column=0, sticky=tk.W, pady=4)
        self.username_var = tk.StringVar()
        username_entry = ttk.Entry(form, textvariable=self.username_var, width=28)
        username_entry.grid(row=0, column=1, padx=(8, 0), pady=4)
        username_entry.focus_set()

        ttk.Label(form, text="Password:").grid(row=1, column=0, sticky=tk.W, pady=4)
        self.password_var = tk.StringVar()
        ttk.Entry(form, textvariable=self.password_var, show="*", width=28).grid(
            row=1, column=1, padx=(8, 0), pady=4
        )

        self.error_var = tk.StringVar()
        ttk.Label(outer, textvariable=self.error_var, foreground="red").pack(pady=(8, 0))

        btn_frame = ttk.Frame(outer)
        btn_frame.pack(pady=(8, 0))
        ttk.Button(btn_frame, text="Cancel", command=self._on_cancel).pack(side=tk.LEFT, padx=4)
        ttk.Button(btn_frame, text="Login", command=self._on_login).pack(side=tk.LEFT, padx=4)

        # Allow Enter to submit
        self.bind("<Return>", lambda _: self._on_login())

        hint = ttk.Label(
            outer,
            text="Default accounts — admin: admin123 | viewer: viewer123",
            foreground="gray",
            font=("", 8),
        )
        hint.pack(pady=(16, 0))

    def _on_login(self) -> None:
        username = self.username_var.get().strip()
        password = self.password_var.get()

        if not username or not password:
            self.error_var.set("Please enter username and password.")
            return

        user = authenticate(self.data, username, password)
        if user is None:
            self.error_var.set("Invalid username or password.")
            self.password_var.set("")
            return

        self.authenticated_user = user
        self.destroy()

    def _on_cancel(self) -> None:
        self.destroy()