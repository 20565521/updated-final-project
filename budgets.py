#!/usr/bin/env python3
"""budgets.py — Budget management dialog for Expense Tracker."""
from __future__ import annotations

import tkinter as tk
from tkinter import ttk, messagebox
from datetime import datetime
from typing import Callable

import models


class BudgetDialog(tk.Toplevel):
    """Dialog for viewing and editing general and category budgets (admin only)."""

    def __init__(self, parent: tk.Widget, data: dict, on_save: Callable):
        super().__init__(parent)
        self.data = data
        self.on_save = on_save

        self.title("Manage Budgets")
        self.resizable(False, False)
        self.grab_set()

        self._build_ui()
        self._load_existing()
        self.wait_window()

    def _build_ui(self) -> None:
        outer = ttk.Frame(self, padding=16)
        outer.pack(fill=tk.BOTH, expand=True)

        # --- General Budget ---
        gen_frame = ttk.LabelFrame(outer, text="General Monthly Budget", padding=10)
        gen_frame.pack(fill=tk.X, pady=(0, 12))

        month = datetime.now().date().isoformat()[:7]
        ttk.Label(gen_frame, text=f"Month: {month}").grid(row=0, column=0, sticky=tk.W)
        ttk.Label(gen_frame, text="Amount ($):").grid(row=1, column=0, sticky=tk.W, pady=4)
        self.gen_amount_var = tk.StringVar()
        ttk.Entry(gen_frame, textvariable=self.gen_amount_var, width=16).grid(row=1, column=1, padx=8)
        ttk.Button(gen_frame, text="Set General Budget", command=self._set_general).grid(
            row=2, column=0, columnspan=2, pady=(8, 0)
        )

        # --- Category Budget ---
        cat_frame = ttk.LabelFrame(outer, text="Category Budget", padding=10)
        cat_frame.pack(fill=tk.X, pady=(0, 12))

        ttk.Label(cat_frame, text="Category:").grid(row=0, column=0, sticky=tk.W)
        self.cat_var = tk.StringVar()
        ttk.Entry(cat_frame, textvariable=self.cat_var, width=16).grid(row=0, column=1, padx=8)

        ttk.Label(cat_frame, text="Amount ($):").grid(row=1, column=0, sticky=tk.W, pady=4)
        self.cat_amount_var = tk.StringVar()
        ttk.Entry(cat_frame, textvariable=self.cat_amount_var, width=16).grid(row=1, column=1, padx=8)
        ttk.Button(cat_frame, text="Set Category Budget", command=self._set_category).grid(
            row=2, column=0, columnspan=2, pady=(8, 0)
        )

        # --- Current Budgets Summary ---
        summary_frame = ttk.LabelFrame(outer, text="Current Budgets", padding=10)
        summary_frame.pack(fill=tk.BOTH, expand=True)

        self.summary_text = tk.Text(summary_frame, height=6, state=tk.DISABLED,
                                    font=("Courier", 10), relief=tk.FLAT)
        self.summary_text.pack(fill=tk.BOTH, expand=True)

        ttk.Button(outer, text="Close", command=self.destroy).pack(pady=(8, 0))

        self._refresh_summary()

    def _load_existing(self) -> None:
        month = datetime.now().date().isoformat()[:7]
        gb = self.data.get("general_budget")
        if gb and gb.get("month") == month:
            self.gen_amount_var.set(str(gb["amount"]))

    def _refresh_summary(self) -> None:
        month = datetime.now().date().isoformat()[:7]
        lines = []
        gb = self.data.get("general_budget")
        if gb:
            lines.append(f"General ({gb['month']}):  ${gb['amount']:.2f}")
        else:
            lines.append("General:  not set")

        cb = self.data.get("category_budgets", {})
        if cb:
            lines.append("")
            lines.append("Category budgets:")
            for cat, info in cb.items():
                spent = models.category_total(self.data, cat, info["month"])
                lines.append(f"  {cat:<16} ${info['amount']:.2f}  (spent: ${spent:.2f})")
        else:
            lines.append("No category budgets set.")

        self.summary_text.config(state=tk.NORMAL)
        self.summary_text.delete("1.0", tk.END)
        self.summary_text.insert(tk.END, "\n".join(lines))
        self.summary_text.config(state=tk.DISABLED)

    def _set_general(self) -> None:
        try:
            amt = float(self.gen_amount_var.get().strip())
        except ValueError:
            messagebox.showerror("Invalid", "Enter a numeric amount.", parent=self)
            return
        month = datetime.now().date().isoformat()[:7]
        models.set_general_budget(self.data, amt, month)
        self._refresh_summary()
        self.on_save()
        messagebox.showinfo("Success", f"General budget set to ${amt:.2f} for {month}.", parent=self)

    def _set_category(self) -> None:
        cat = self.cat_var.get().strip()
        if not cat:
            messagebox.showerror("Invalid", "Enter a category name.", parent=self)
            return
        try:
            amt = float(self.cat_amount_var.get().strip())
        except ValueError:
            messagebox.showerror("Invalid", "Enter a numeric amount.", parent=self)
            return

        month = datetime.now().date().isoformat()[:7]

        # Validate against general budget
        gb = self.data.get("general_budget")
        if gb and gb.get("month") == month:
            other_total = sum(
                float(v["amount"])
                for k, v in self.data.get("category_budgets", {}).items()
                if v.get("month") == month and k != cat
            )
            if other_total + amt > float(gb["amount"]):
                messagebox.showerror(
                    "Over limit",
                    f"Category budgets would exceed the general budget of ${gb['amount']:.2f}.",
                    parent=self,
                )
                return

        models.set_category_budget(self.data, cat, amt, month)
        self._refresh_summary()
        self.on_save()
        messagebox.showinfo("Success", f"Budget for '{cat}' set to ${amt:.2f} for {month}.", parent=self)
