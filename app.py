#!/usr/bin/env python3
"""app.py — Main application window for Expense Tracker."""
from __future__ import annotations

import csv
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
from datetime import datetime
from typing import Optional

import models
from budgets import BudgetDialog


class ExpenseApp(tk.Tk):
    """Main application window. Requires a logged-in user to function."""

    def __init__(self, user: models.User, data: dict):
        super().__init__()
        self.user = user
        self.data = data
        self._edit_id: Optional[int] = None  # tracks the expense being edited

        self.title(f"Expense Tracker — {user.username} ({user.role})")
        self.minsize(700, 400)

        # Center the window on screen
        w, h = 920, 520
        self.update_idletasks()
        sw = self.winfo_screenwidth()
        sh = self.winfo_screenheight()
        x = (sw - w) // 2
        y = (sh - h) // 2
        self.geometry(f"{w}x{h}+{x}+{y}")

        self._build_menu()
        self._build_ui()
        self.refresh()

    # ------------------------------------------------------------------
    # UI construction
    # ------------------------------------------------------------------

    def _build_menu(self) -> None:
        menubar = tk.Menu(self)
        self.config(menu=menubar)

        file_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="File", menu=file_menu)
        file_menu.add_command(label="Export CSV…", command=self.export_csv)
        file_menu.add_separator()
        file_menu.add_command(label="Quit", command=self.destroy)

        if self.user.role == "admin":
            admin_menu = tk.Menu(menubar, tearoff=0)
            menubar.add_cascade(label="Admin", menu=admin_menu)
            admin_menu.add_command(label="Manage Budgets…", command=self._open_budget_dialog)

        help_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="Help", menu=help_menu)
        help_menu.add_command(label="Show Total", command=self.show_total)

    def _build_ui(self) -> None:
        # ---- Top: form panel ----
        form_frame = ttk.LabelFrame(self, text="Expense Details", padding=10)
        form_frame.pack(side=tk.TOP, fill=tk.X, padx=10, pady=(10, 0))

        fields = [
            ("Amount ($):", "amount_var", False),
            ("Category:", "category_var", False),
            ("Date (YYYY-MM-DD):", "date_var", False),
            ("Description:", "desc_var", False),
        ]

        defaults = ["", "misc", datetime.now().date().isoformat(), ""]

        for col, (label, attr, _) in enumerate(fields):
            ttk.Label(form_frame, text=label).grid(row=0, column=col * 2, sticky=tk.W, padx=(0 if col == 0 else 8, 0))
            var = tk.StringVar(value=defaults[col])
            setattr(self, attr, var)
            ttk.Entry(form_frame, textvariable=var, width=18).grid(row=0, column=col * 2 + 1, padx=(4, 8))

        # Buttons row
        btn_frame = ttk.Frame(form_frame)
        btn_frame.grid(row=1, column=0, columnspan=8, pady=(10, 0))

        self.save_btn = ttk.Button(btn_frame, text="Add Expense", command=self._on_save)
        self.save_btn.pack(side=tk.LEFT, padx=4)

        self.cancel_btn = ttk.Button(btn_frame, text="Cancel Edit", command=self._cancel_edit, state=tk.DISABLED)
        self.cancel_btn.pack(side=tk.LEFT, padx=4)

        ttk.Button(btn_frame, text="Edit Selected", command=self._edit_selected).pack(side=tk.LEFT, padx=4)
        ttk.Button(btn_frame, text="Remove Selected", command=self._remove_selected).pack(side=tk.LEFT, padx=4)
        ttk.Button(btn_frame, text="Show Total", command=self.show_total).pack(side=tk.LEFT, padx=4)
        ttk.Button(btn_frame, text="Export CSV…", command=self.export_csv).pack(side=tk.LEFT, padx=4)

        # ---- Middle: treeview ----
        tree_frame = ttk.Frame(self)
        tree_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=8)

        cols = ("id", "date", "amount", "category", "description", "owner")
        self.tree = ttk.Treeview(tree_frame, columns=cols, show="headings", selectmode="browse")

        col_widths = {"id": 40, "date": 100, "amount": 80, "category": 100,
                      "description": 340, "owner": 100}
        for c in cols:
            # Hide 'owner' column for viewers (they only see their own expenses)
            if c == "owner" and self.user.role != "admin":
                self.tree.column(c, width=0, stretch=False)
                self.tree.heading(c, text="")
            else:
                self.tree.heading(c, text=c.title(), command=lambda _c=c: self._sort_by(_c))
                self.tree.column(c, width=col_widths.get(c, 100), anchor=tk.W)

        scrollbar = ttk.Scrollbar(tree_frame, orient=tk.VERTICAL, command=self.tree.yview)
        self.tree.configure(yscrollcommand=scrollbar.set)
        self.tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        self.tree.bind("<Double-1>", lambda _: self._edit_selected())

        # ---- Bottom: status bar ----
        self.status_var = tk.StringVar()
        status_bar = ttk.Label(self, textvariable=self.status_var, relief=tk.SUNKEN, anchor=tk.W, padding=(4, 2))
        status_bar.pack(side=tk.BOTTOM, fill=tk.X)

        self._sort_col: Optional[str] = None
        self._sort_rev: bool = False

    # ------------------------------------------------------------------
    # Data / refresh
    # ------------------------------------------------------------------

    def refresh(self) -> None:
        """Reload expenses from data and repopulate the treeview."""
        self.data = models.load_data()
        expenses = models.get_expenses(self.data, self.user)

        for row in self.tree.get_children():
            self.tree.delete(row)

        for exp in expenses:
            self.tree.insert("", tk.END, iid=str(exp.id), values=(
                exp.id, exp.date, f"${exp.amount:.2f}", exp.category,
                exp.description, exp.owner,
            ))

        total = sum(e.amount for e in expenses)
        month = datetime.now().date().isoformat()[:7]
        gb = self.data.get("general_budget")
        budget_str = f"  |  Monthly budget: ${gb['amount']:.2f}" if gb and gb.get("month") == month else ""
        self.status_var.set(
            f"{len(expenses)} expense(s)  |  Total: ${total:.2f}{budget_str}"
            f"  |  Logged in as: {self.user.username} ({self.user.role})"
        )

    # ------------------------------------------------------------------
    # CRUD actions
    # ------------------------------------------------------------------

    def _on_save(self) -> None:
        """Add a new expense OR update an existing one (edit mode)."""
        amount_s = self.amount_var.get().strip()
        try:
            amount = float(amount_s)
            if amount <= 0:
                raise ValueError
        except ValueError:
            messagebox.showerror("Invalid amount", "Please enter a positive number for the amount.")
            return

        date = self.date_var.get().strip()
        try:
            datetime.strptime(date, "%Y-%m-%d")
        except ValueError:
            messagebox.showerror("Invalid date", "Date must be in YYYY-MM-DD format.")
            return

        category = self.category_var.get().strip() or "misc"
        description = self.desc_var.get().strip()

        if self._edit_id is not None:
            # Update existing
            models.update_expense(self.data, self._edit_id, date, amount, category, description)
            self._cancel_edit()
        else:
            # Add new
            exp = models.add_expense(self.data, date, amount, category, description, self.user.username)
            warning = models.check_budget_threshold(self.data, exp)
            if warning:
                messagebox.showwarning("Budget Alert", warning)
            self._clear_form()

        self.refresh()

    def _edit_selected(self) -> None:
        sel = self.tree.selection()
        if not sel:
            messagebox.showinfo("Edit", "Select an expense row to edit.")
            return

        expense_id = int(sel[0])
        exp = next((models.Expense(**e) for e in self.data["expenses"] if e["id"] == expense_id), None)
        if exp is None:
            messagebox.showerror("Error", "Expense not found.")
            return

        # Viewers can only edit their own expenses
        if self.user.role != "admin" and exp.owner != self.user.username:
            messagebox.showerror("Permission denied", "You can only edit your own expenses.")
            return

        self._edit_id = expense_id
        self.amount_var.set(str(exp.amount))
        self.category_var.set(exp.category)
        self.date_var.set(exp.date)
        self.desc_var.set(exp.description)

        self.save_btn.config(text="Save Changes")
        self.cancel_btn.config(state=tk.NORMAL)

    def _cancel_edit(self) -> None:
        self._edit_id = None
        self._clear_form()
        self.save_btn.config(text="Add Expense")
        self.cancel_btn.config(state=tk.DISABLED)

    def _remove_selected(self) -> None:
        sel = self.tree.selection()
        if not sel:
            messagebox.showinfo("Remove", "Select an expense row to remove.")
            return

        expense_id = int(sel[0])
        exp = next((models.Expense(**e) for e in self.data["expenses"] if e["id"] == expense_id), None)
        if exp is None:
            return

        if self.user.role != "admin" and exp.owner != self.user.username:
            messagebox.showerror("Permission denied", "You can only remove your own expenses.")
            return

        if not messagebox.askyesno("Confirm", "Remove this expense?"):
            return

        models.delete_expense(self.data, expense_id)

        if self._edit_id == expense_id:
            self._cancel_edit()

        self.refresh()

    def _clear_form(self) -> None:
        self.amount_var.set("")
        self.category_var.set("misc")
        self.date_var.set(datetime.now().date().isoformat())
        self.desc_var.set("")

    # ------------------------------------------------------------------
    # Sorting
    # ------------------------------------------------------------------

    def _sort_by(self, col: str) -> None:
        rows = [(self.tree.set(iid, col), iid) for iid in self.tree.get_children()]
        reverse = self._sort_col == col and not self._sort_rev
        try:
            rows.sort(key=lambda t: float(t[0].replace("$", "")), reverse=reverse)
        except ValueError:
            rows.sort(key=lambda t: t[0].lower(), reverse=reverse)
        for index, (_, iid) in enumerate(rows):
            self.tree.move(iid, "", index)
        self._sort_col = col
        self._sort_rev = reverse

    # ------------------------------------------------------------------
    # Other features
    # ------------------------------------------------------------------

    def show_total(self) -> None:
        expenses = models.get_expenses(self.data, self.user)
        total = sum(e.amount for e in expenses)
        messagebox.showinfo("Total", f"Total expenses: ${total:.2f}")

    def export_csv(self) -> None:
        expenses = models.get_expenses(self.data, self.user)
        if not expenses:
            messagebox.showinfo("Export", "No expenses to export.")
            return

        path = filedialog.asksaveasfilename(
            defaultextension=".csv",
            filetypes=[("CSV files", "*.csv")],
            initialfile="expenses_export.csv",
        )
        if not path:
            return

        with open(path, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(["id", "date", "amount", "category", "description", "owner"])
            for e in expenses:
                writer.writerow([e.id, e.date, f"{e.amount:.2f}", e.category, e.description, e.owner])

        messagebox.showinfo("Export", f"Exported {len(expenses)} row(s) to:\n{path}")

    def _open_budget_dialog(self) -> None:
        BudgetDialog(self, self.data, on_save=self.refresh)