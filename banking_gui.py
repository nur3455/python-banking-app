#py banking_gui.py
"""Python Banking Program: window (GUI) version.

Run with:  python banking_gui.py
Uses the same Account logic as banking.py, so both versions share one save file.

Features: PIN login, light/dark theme, deposit/withdraw, transaction history
with delete options.
"""

import time
import tkinter as tk
from tkinter import messagebox, ttk
from typing import Callable, Optional

from banking import PIN_MAX, PIN_MIN, Account, BankError, money, parse_amount

# ----------------------------------------------------------------------
# Settings
# ----------------------------------------------------------------------
FONT = "Segoe UI"
MAX_ATTEMPTS = 3
LOCK_SECONDS = 30

THEMES = {
    "dark": {
        "bg": "#0b1020", "card": "#151c33", "field": "#1d2745",
        "line": "#26315a", "select": "#2a3560",
        "text": "#e8ecf8", "muted": "#8b97b8",
        "green": "#34d399", "red": "#f87171", "accent": "#6366f1",
    },
    "light": {
        "bg": "#eef2f9", "card": "#ffffff", "field": "#f1f5f9",
        "line": "#dbe3f0", "select": "#e0e7ff",
        "text": "#0f172a", "muted": "#64748b",
        "green": "#059669", "red": "#dc2626", "accent": "#4f46e5",
    },
}


def make_button(parent, text, bg, fg, command, size=11, pady=9) -> tk.Button:
    return tk.Button(
        parent, text=text, command=command, bg=bg, fg=fg,
        activebackground=bg, activeforeground=fg,
        font=(FONT, size, "bold"), relief="flat", bd=0, cursor="hand2",
        pady=pady, highlightthickness=0,
    )


# ----------------------------------------------------------------------
# A small pop-up window with one or more PIN fields
# ----------------------------------------------------------------------
class FieldsDialog(tk.Toplevel):
    """Pop-up with hidden-text fields.

    `submit(values)` runs when the user confirms. It returns an error
    message (the dialog stays open) or None (the dialog closes).
    """

    def __init__(self, app: "BankApp", title: str, labels: list[str],
                 submit: Callable[[list[str]], Optional[str]],
                 action_text: str = "Save") -> None:
        super().__init__(app)
        c = app.c
        self.submit = submit
        self.title(title)
        self.configure(bg=c["bg"], padx=26, pady=22)
        self.resizable(False, False)
        self.transient(app)

        tk.Label(self, text=title, bg=c["bg"], fg=c["text"],
                 font=(FONT, 15, "bold")).pack(anchor="w", pady=(0, 6))

        self.vars: list[tk.StringVar] = []
        self.entries: list[tk.Entry] = []
        for label in labels:
            tk.Label(self, text=label, bg=c["bg"], fg=c["muted"],
                     font=(FONT, 9, "bold")).pack(anchor="w", pady=(10, 2))
            var = tk.StringVar()
            entry = app.pin_entry(self, var, font_size=14, width=24)
            entry.pack(fill="x", ipady=6)
            self.vars.append(var)
            self.entries.append(entry)

        self.error = tk.Label(self, text="", bg=c["bg"], fg=c["red"],
                              font=(FONT, 9), anchor="w")
        self.error.pack(fill="x", pady=(12, 0))

        row = tk.Frame(self, bg=c["bg"])
        row.pack(fill="x", pady=(6, 0))
        row.columnconfigure((0, 1), weight=1, uniform="b")
        make_button(row, "Cancel", c["field"], c["text"], self.destroy).grid(
            row=0, column=0, sticky="ew", padx=(0, 6))
        make_button(row, action_text, c["accent"], "white", self._submit).grid(
            row=0, column=1, sticky="ew", padx=(6, 0))

        self.bind("<Return>", lambda _e: self._submit())
        self.bind("<Escape>", lambda _e: self.destroy())
        self.entries[0].focus_set()
        self.after(60, self._grab)

    def _grab(self) -> None:
        try:
            self.grab_set()
        except tk.TclError:
            pass

    def _submit(self) -> None:
        message = self.submit([v.get() for v in self.vars])
        if message:
            self.error.configure(text=message)
        else:
            self.destroy()


# ----------------------------------------------------------------------
# Main application
# ----------------------------------------------------------------------
class BankApp(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title("Python Bank")
        self.geometry("500x700")
        self.minsize(440, 600)

        self.account = Account.load()
        self.amount_var = tk.StringVar()
        self.pin_var = tk.StringVar()
        self.new_pin_var = tk.StringVar()
        self.confirm_pin_var = tk.StringVar()

        self.failed_attempts = 0
        self.locked_until = 0.0
        self.screen = ""
        self.body: Optional[tk.Frame] = None

        self._apply_theme()
        self.start()

    # ------------------------------------------------------------------
    # Theme and screen switching
    # ------------------------------------------------------------------
    @property
    def c(self) -> dict:
        return THEMES[self.account.theme]

    def _apply_theme(self) -> None:
        c = self.c
        self.configure(bg=c["bg"])
        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure(
            "Treeview", background=c["card"], fieldbackground=c["card"],
            foreground=c["text"], rowheight=30, borderwidth=0,
            font=(FONT, 10),
        )
        style.configure(
            "Treeview.Heading", background=c["card"], foreground=c["muted"],
            borderwidth=0, relief="flat", font=(FONT, 9, "bold"),
        )
        style.map(
            "Treeview",
            background=[("selected", c["select"])],
            foreground=[("selected", c["text"])],
        )
        style.map("Treeview.Heading", background=[("active", c["card"])])
        style.configure("Treeview", bordercolor=c["card"],
                        lightcolor=c["card"], darkcolor=c["card"])
        style.configure(
            "Vertical.TScrollbar", background=c["line"], troughcolor=c["card"],
            bordercolor=c["card"], arrowcolor=c["muted"],
            lightcolor=c["card"], darkcolor=c["card"],
        )
        style.map("Vertical.TScrollbar",
                  background=[("!active", c["line"]), ("active", c["muted"])])

    def _new_screen(self, name: str) -> tk.Frame:
        if self.body is not None:
            self.body.destroy()
        self.screen = name
        self.body = tk.Frame(self, bg=self.c["bg"])
        self.body.pack(fill="both", expand=True)
        return self.body

    def start(self) -> None:
        if self.account.has_pin:
            self.show_login()
        elif not self.account.pin_skipped:
            self.show_setup()
        else:
            self.show_main()

    # ------------------------------------------------------------------
    # Shared widget helpers
    # ------------------------------------------------------------------
    def _digits_only(self, proposed: str) -> bool:
        return proposed == "" or (proposed.isdigit() and len(proposed) <= PIN_MAX)

    def pin_entry(self, parent, var, font_size=22, width=10) -> tk.Entry:
        c = self.c
        return tk.Entry(
            parent, textvariable=var, show="●", justify="center",
            font=(FONT, font_size), width=width, bg=c["field"], fg=c["text"],
            insertbackground=c["text"], relief="flat", highlightthickness=2,
            highlightbackground=c["line"], highlightcolor=c["accent"],
            validate="key",
            validatecommand=(self.register(self._digits_only), "%P"),
        )

    def _title_block(self, parent, icon: str, title: str, subtitle: str) -> None:
        c = self.c
        tk.Label(parent, text=icon, bg=c["bg"], font=(FONT, 46)).pack(pady=(80, 4))
        tk.Label(parent, text=title, bg=c["bg"], fg=c["text"],
                 font=(FONT, 20, "bold")).pack()
        tk.Label(parent, text=subtitle, bg=c["bg"], fg=c["muted"],
                 font=(FONT, 10)).pack(pady=(4, 18))

    # ------------------------------------------------------------------
    # Screen: first-time PIN setup
    # ------------------------------------------------------------------
    def show_setup(self) -> None:
        c = self.c
        f = self._new_screen("setup")
        self._title_block(f, "🔐", "Protect your account",
                          f"Create a {PIN_MIN}-{PIN_MAX} digit PIN")
        self.new_pin_var.set("")
        self.confirm_pin_var.set("")

        tk.Label(f, text="New PIN", bg=c["bg"], fg=c["muted"],
                 font=(FONT, 9, "bold")).pack()
        first = self.pin_entry(f, self.new_pin_var)
        first.pack(pady=(2, 10), ipady=6)
        first.focus_set()

        tk.Label(f, text="Confirm PIN", bg=c["bg"], fg=c["muted"],
                 font=(FONT, 9, "bold")).pack()
        second = self.pin_entry(f, self.confirm_pin_var)
        second.pack(pady=(2, 10), ipady=6)
        second.bind("<Return>", lambda _e: self.do_setup())

        self.setup_msg = tk.Label(f, text="", bg=c["bg"], fg=c["red"],
                                  font=(FONT, 10))
        self.setup_msg.pack(pady=(0, 8))

        make_button(f, "Set PIN", c["accent"], "white", self.do_setup,
                    size=12, pady=10).pack(padx=90, fill="x")
        skip = tk.Label(f, text="Skip for now", bg=c["bg"], fg=c["muted"],
                        font=(FONT, 10, "underline"), cursor="hand2")
        skip.pack(pady=16)
        skip.bind("<Button-1>", lambda _e: self.skip_setup())

    def do_setup(self) -> None:
        if self.new_pin_var.get() != self.confirm_pin_var.get():
            self.setup_msg.configure(text="The two PINs do not match.")
            return
        try:
            self.account.set_pin(self.new_pin_var.get())
        except BankError as e:
            self.setup_msg.configure(text=str(e))
            return
        self.account.save()
        self.show_main("PIN created. Keep it safe!", self.c["green"])

    def skip_setup(self) -> None:
        self.account.pin_skipped = True
        self.account.save()
        self.show_main()

    # ------------------------------------------------------------------
    # Screen: login
    # ------------------------------------------------------------------
    def show_login(self) -> None:
        c = self.c
        f = self._new_screen("login")
        self._title_block(f, "🔒", "Welcome back", "Enter your PIN to unlock")
        self.pin_var.set("")

        entry = self.pin_entry(f, self.pin_var, font_size=24)
        entry.pack(ipady=8)
        entry.focus_set()
        entry.bind("<Return>", lambda _e: self.try_login())

        self.login_msg = tk.Label(f, text="", bg=c["bg"], fg=c["red"],
                                  font=(FONT, 10))
        self.login_msg.pack(pady=14)

        self.login_btn = make_button(f, "Unlock", c["accent"], "white",
                                     self.try_login, size=12, pady=10)
        self.login_btn.pack(padx=90, fill="x")
        self._tick_lock()

    def try_login(self) -> None:
        if self.locked_until - time.time() > 0:
            return
        if self.account.check_pin(self.pin_var.get()):
            self.failed_attempts = 0
            self.show_main()
            return

        self.failed_attempts += 1
        self.pin_var.set("")
        if self.failed_attempts >= MAX_ATTEMPTS:
            self.failed_attempts = 0
            self.locked_until = time.time() + LOCK_SECONDS
            self._tick_lock()
        else:
            left = MAX_ATTEMPTS - self.failed_attempts
            self.login_msg.configure(text=f"Wrong PIN. {left} attempts left.")

    def _tick_lock(self) -> None:
        if self.screen != "login":
            return
        remaining = int(self.locked_until - time.time() + 0.999)
        if remaining > 0:
            self.login_msg.configure(
                text=f"Too many attempts. Try again in {remaining}s.")
            self.login_btn.configure(state="disabled")
            self.after(500, self._tick_lock)
        else:
            self.login_btn.configure(state="normal")

    # ------------------------------------------------------------------
    # Screen: main
    # ------------------------------------------------------------------
    def show_main(self, message: str = "", color: str = "") -> None:
        c = self.c
        f = self._new_screen("main")

        # Header
        header = tk.Frame(f, bg=c["bg"])
        header.pack(fill="x", padx=24, pady=(20, 4))
        tk.Label(header, text="🏦  Python Bank", bg=c["bg"], fg=c["text"],
                 font=(FONT, 17, "bold")).pack(side="left")
        self.settings_btn = make_button(header, "⚙", c["bg"], c["muted"],
                                        self.open_settings, size=15, pady=0)
        self.settings_btn.pack(side="right")
        theme_icon = "☀" if self.account.theme == "dark" else "🌙"
        make_button(header, theme_icon, c["bg"], c["muted"],
                    self.toggle_theme, size=15, pady=0).pack(side="right", padx=4)

        # Balance card
        card = tk.Frame(f, bg=c["accent"])
        card.pack(fill="x", padx=24, pady=(10, 6))
        tk.Label(card, text="CURRENT BALANCE", bg=c["accent"], fg="#c7d2fe",
                 font=(FONT, 9, "bold")).pack(pady=(18, 0))
        self.balance_label = tk.Label(card, text="", bg=c["accent"], fg="white",
                                      font=(FONT, 32, "bold"))
        self.balance_label.pack(pady=(2, 18))

        # Amount and buttons
        actions = tk.Frame(f, bg=c["bg"])
        actions.pack(fill="x", padx=24, pady=(12, 4))
        tk.Label(actions, text="Amount", bg=c["bg"], fg=c["muted"],
                 font=(FONT, 9, "bold")).pack(anchor="w")
        entry = tk.Entry(
            actions, textvariable=self.amount_var, font=(FONT, 16),
            bg=c["card"], fg=c["text"], insertbackground=c["text"],
            relief="flat", highlightthickness=2,
            highlightbackground=c["line"], highlightcolor=c["accent"],
        )
        entry.pack(fill="x", ipady=8, pady=(4, 10))
        entry.focus_set()
        entry.bind("<Return>", lambda _e: self.on_deposit())

        buttons = tk.Frame(actions, bg=c["bg"])
        buttons.pack(fill="x")
        buttons.columnconfigure((0, 1), weight=1, uniform="b")
        make_button(buttons, "＋  Deposit", c["green"], "white",
                    self.on_deposit, size=12, pady=10).grid(
            row=0, column=0, sticky="ew", padx=(0, 6))
        make_button(buttons, "－  Withdraw", c["red"], "white",
                    self.on_withdraw, size=12, pady=10).grid(
            row=0, column=1, sticky="ew", padx=(6, 0))

        # Status bar (packed before history so it always keeps its space)
        self.status = tk.Label(f, text=message, bg=c["bg"],
                               fg=color or c["muted"], font=(FONT, 10),
                               anchor="w")
        self.status.pack(side="bottom", fill="x", padx=24, pady=(0, 14))

        # History header with delete buttons
        top = tk.Frame(f, bg=c["bg"])
        top.pack(fill="x", padx=24, pady=(16, 6))
        tk.Label(top, text="Transaction history", bg=c["bg"], fg=c["text"],
                 font=(FONT, 12, "bold")).pack(side="left")
        make_button(top, "Clear all", c["bg"], c["red"], self.clear_all,
                    size=9, pady=2).pack(side="right")
        make_button(top, "Delete selected", c["bg"], c["muted"],
                    self.delete_selected, size=9, pady=2).pack(side="right",
                                                              padx=8)

        # History table
        wrap = tk.Frame(f, bg=c["card"])
        wrap.pack(fill="both", expand=True, padx=24, pady=(0, 8))
        self.tree = ttk.Treeview(
            wrap, columns=("date", "type", "amount", "balance"),
            show="headings", selectmode="extended",
        )
        for name, title, width, anchor in (
            ("date", "Date", 140, "w"), ("type", "Type", 70, "w"),
            ("amount", "Amount", 90, "e"), ("balance", "Balance", 100, "e"),
        ):
            self.tree.heading(name, text=title)
            self.tree.column(name, width=width, anchor=anchor)
        self.tree.configure(style="Treeview")
        self.tree.tag_configure("deposit", foreground=c["green"])
        self.tree.tag_configure("withdraw", foreground=c["red"])
        self.tree.bind("<Delete>", lambda _e: self.delete_selected())

        scroll = ttk.Scrollbar(wrap, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=scroll.set)
        self.tree.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")

        self.empty_label = tk.Label(
            wrap, text="No transactions yet", bg=c["card"], fg=c["muted"],
            font=(FONT, 11))

        self.refresh()

    # ------------------------------------------------------------------
    # Money actions
    # ------------------------------------------------------------------
    def on_deposit(self) -> None:
        self._run(self.account.deposit, "Deposited")

    def on_withdraw(self) -> None:
        self._run(self.account.withdraw, "Withdrew")

    def _run(self, operation, verb: str) -> None:
        try:
            amount = parse_amount(self.amount_var.get())
            operation(amount)
        except BankError as e:
            self.set_status(str(e), self.c["red"])
            return
        self.account.save()
        self.amount_var.set("")
        self.refresh()
        self.set_status(f"{verb} {money(amount)}", self.c["green"])

    # ------------------------------------------------------------------
    # History actions
    # ------------------------------------------------------------------
    def delete_selected(self) -> None:
        selected = self.tree.selection()
        if not selected:
            self.set_status("Select a transaction first (Ctrl+click for many).",
                            self.c["muted"])
            return
        if not messagebox.askyesno(
            "Delete transactions",
            f"Delete {len(selected)} transaction(s) from the history?\n\n"
            "Your balance will not change.",
        ):
            return
        self.account.delete_transactions(int(i) for i in selected)
        self.account.save()
        self.refresh()
        self.set_status(f"Deleted {len(selected)} transaction(s).",
                        self.c["green"])

    def clear_all(self) -> None:
        if not self.account.history:
            self.set_status("History is already empty.", self.c["muted"])
            return
        if not messagebox.askyesno(
            "Clear history",
            "Delete the ENTIRE history?\n\nYour balance will not change.",
        ):
            return
        self.account.clear_history()
        self.account.save()
        self.refresh()
        self.set_status("History cleared.", self.c["green"])

    # ------------------------------------------------------------------
    # Settings, theme, PIN management
    # ------------------------------------------------------------------
    def toggle_theme(self) -> None:
        self.account.theme = "light" if self.account.theme == "dark" else "dark"
        self.account.save()
        self._apply_theme()
        self.show_main()

    def open_settings(self) -> None:
        c = self.c
        menu = tk.Menu(self, tearoff=0, bg=c["card"], fg=c["text"],
                       activebackground=c["accent"], activeforeground="white",
                       bd=0, font=(FONT, 10))
        if self.account.has_pin:
            menu.add_command(label="  Change PIN", command=self.change_pin)
            menu.add_command(label="  Remove PIN", command=self.remove_pin)
            menu.add_separator()
            menu.add_command(label="  Lock now", command=self.show_login)
        else:
            menu.add_command(label="  Set PIN", command=self.set_pin)
        x = self.settings_btn.winfo_rootx()
        y = self.settings_btn.winfo_rooty() + self.settings_btn.winfo_height()
        menu.tk_popup(x, y)

    def set_pin(self) -> None:
        def submit(values):
            if values[0] != values[1]:
                return "The two PINs do not match."
            try:
                self.account.set_pin(values[0])
            except BankError as e:
                return str(e)
            self.account.save()
            self.set_status("PIN created.", self.c["green"])

        FieldsDialog(self, "Set PIN", ["New PIN", "Confirm PIN"], submit, "Set PIN")

    def change_pin(self) -> None:
        def submit(values):
            if not self.account.check_pin(values[0]):
                return "Current PIN is wrong."
            if values[1] != values[2]:
                return "The two new PINs do not match."
            try:
                self.account.set_pin(values[1])
            except BankError as e:
                return str(e)
            self.account.save()
            self.set_status("PIN changed.", self.c["green"])

        FieldsDialog(self, "Change PIN",
                     ["Current PIN", "New PIN", "Confirm new PIN"],
                     submit, "Change")

    def remove_pin(self) -> None:
        def submit(values):
            if not self.account.check_pin(values[0]):
                return "Current PIN is wrong."
            self.account.remove_pin()
            self.account.save()
            self.set_status("PIN removed.", self.c["green"])

        FieldsDialog(self, "Remove PIN", ["Current PIN"], submit, "Remove")

    # ------------------------------------------------------------------
    # Display
    # ------------------------------------------------------------------
    def set_status(self, message: str, color: str) -> None:
        self.status.configure(text=message, fg=color)

    def refresh(self) -> None:
        self.balance_label.configure(text=money(self.account.balance))

        self.tree.delete(*self.tree.get_children())
        # The row id is the position in the history list, so we can delete by id.
        for index in range(len(self.account.history) - 1, -1, -1):  # newest first
            t = self.account.history[index]
            sign = "+" if t.kind == "deposit" else "-"
            self.tree.insert(
                "", "end", iid=str(index), tags=(t.kind,),
                values=(t.timestamp, t.kind.capitalize(),
                        f"{sign}{t.amount:,.2f}", f"{t.balance_after:,.2f}"),
            )

        if self.account.history:
            self.empty_label.place_forget()
        else:
            self.empty_label.place(relx=0.5, rely=0.45, anchor="center")


if __name__ == "__main__":
    BankApp().mainloop()