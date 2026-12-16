"""Python Banking Program

A small command-line banking app with colored output, transaction
history, and automatic saving to a local JSON file.
"""

from __future__ import annotations

import getpass
import hashlib
import hmac
import json
import os
import secrets
import sys
from dataclasses import dataclass, field
from datetime import datetime
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from pathlib import Path

# ----------------------------------------------------------------------
# Settings
# ----------------------------------------------------------------------
CURRENCY = "¥"
DATA_FILE = Path(__file__).with_name("account.json")
CENT = Decimal("0.01")
WIDTH = 44
HISTORY_LIMIT = 10
PIN_MIN, PIN_MAX = 4, 6
PBKDF2_ROUNDS = 200_000


# ----------------------------------------------------------------------
# Terminal styling
# ----------------------------------------------------------------------
def _supports_color() -> bool:
    return sys.stdout.isatty() and "NO_COLOR" not in os.environ


class Style:
    """ANSI color codes. All empty strings if the terminal has no color."""

    _on = _supports_color()
    RESET = "\033[0m" if _on else ""
    BOLD = "\033[1m" if _on else ""
    DIM = "\033[2m" if _on else ""
    RED = "\033[91m" if _on else ""
    GREEN = "\033[92m" if _on else ""
    YELLOW = "\033[93m" if _on else ""
    CYAN = "\033[96m" if _on else ""


def setup_terminal() -> None:
    """Enable UTF-8 output and ANSI colors (needed on Windows)."""
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except AttributeError:
        pass
    if os.name == "nt":
        os.system("")  # turns on ANSI escape support in Windows terminals


def box(title: str) -> None:
    line = "═" * (WIDTH - 2)
    print(f"{Style.CYAN}╔{line}╗")
    print(f"║{title.center(WIDTH - 2)}║")
    print(f"╚{line}╝{Style.RESET}")


def success(message: str) -> None:
    print(f"{Style.GREEN}✔ {message}{Style.RESET}")


def error(message: str) -> None:
    print(f"{Style.RED}✘ {message}{Style.RESET}")


# ----------------------------------------------------------------------
# Errors
# ----------------------------------------------------------------------
class BankError(Exception):
    """Base class for all banking errors."""


class InvalidAmountError(BankError):
    pass


class InsufficientFundsError(BankError):
    pass


class InvalidPinError(BankError):
    pass


# ----------------------------------------------------------------------
# Account model
# ----------------------------------------------------------------------
def money(value: Decimal) -> str:
    return f"{value:,.2f}{CURRENCY}"


@dataclass
class Transaction:
    kind: str  # "deposit" or "withdraw"
    amount: Decimal
    balance_after: Decimal
    timestamp: str = field(
        default_factory=lambda: datetime.now().strftime("%Y-%m-%d %H:%M")
    )


@dataclass
class Account:
    balance: Decimal = Decimal("0.00")
    history: list[Transaction] = field(default_factory=list)
    pin_salt: str = ""
    pin_hash: str = ""
    pin_skipped: bool = False
    theme: str = "dark"

    # --- money ---------------------------------------------------------
    def deposit(self, amount: Decimal) -> None:
        self._check_positive(amount)
        self.balance += amount
        self.history.append(Transaction("deposit", amount, self.balance))

    def withdraw(self, amount: Decimal) -> None:
        self._check_positive(amount)
        if amount > self.balance:
            raise InsufficientFundsError(
                f"Insufficient funds. You only have {money(self.balance)}."
            )
        self.balance -= amount
        self.history.append(Transaction("withdraw", amount, self.balance))

    @staticmethod
    def _check_positive(amount: Decimal) -> None:
        if amount <= 0:
            raise InvalidAmountError("Amount must be greater than 0.")

    # --- history -------------------------------------------------------
    def delete_transactions(self, indices) -> None:
        """Remove entries from the history log. The balance does not change."""
        drop = set(indices)
        self.history = [t for i, t in enumerate(self.history) if i not in drop]

    def clear_history(self) -> None:
        self.history.clear()

    # --- PIN -----------------------------------------------------------
    @property
    def has_pin(self) -> bool:
        return bool(self.pin_hash)

    @staticmethod
    def _hash_pin(pin: str, salt_hex: str) -> str:
        return hashlib.pbkdf2_hmac(
            "sha256", pin.encode(), bytes.fromhex(salt_hex), PBKDF2_ROUNDS
        ).hex()

    def set_pin(self, pin: str) -> None:
        if not (pin.isdigit() and PIN_MIN <= len(pin) <= PIN_MAX):
            raise InvalidPinError(
                f"PIN must be {PIN_MIN} to {PIN_MAX} digits (numbers only)."
            )
        self.pin_salt = secrets.token_hex(16)
        self.pin_hash = self._hash_pin(pin, self.pin_salt)

    def check_pin(self, pin: str) -> bool:
        if not self.has_pin:
            return True
        return hmac.compare_digest(self._hash_pin(pin, self.pin_salt), self.pin_hash)

    def remove_pin(self) -> None:
        self.pin_salt = ""
        self.pin_hash = ""
        self.pin_skipped = True  # do not ask again on startup

    # --- saving and loading -------------------------------------------
    def save(self, path: Path = DATA_FILE) -> None:
        data = {
            "balance": str(self.balance),
            "pin_salt": self.pin_salt,
            "pin_hash": self.pin_hash,
            "pin_skipped": self.pin_skipped,
            "theme": self.theme,
            "history": [
                {
                    "kind": t.kind,
                    "amount": str(t.amount),
                    "balance_after": str(t.balance_after),
                    "timestamp": t.timestamp,
                }
                for t in self.history
            ],
        }
        path.write_text(json.dumps(data, indent=2), encoding="utf-8")

    @classmethod
    def load(cls, path: Path = DATA_FILE) -> "Account":
        if not path.exists():
            return cls()
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            theme = data.get("theme", "dark")
            return cls(
                balance=Decimal(data["balance"]),
                history=[
                    Transaction(
                        kind=t["kind"],
                        amount=Decimal(t["amount"]),
                        balance_after=Decimal(t["balance_after"]),
                        timestamp=t["timestamp"],
                    )
                    for t in data["history"]
                ],
                pin_salt=data.get("pin_salt", ""),
                pin_hash=data.get("pin_hash", ""),
                pin_skipped=bool(data.get("pin_skipped", False)),
                theme=theme if theme in ("dark", "light") else "dark",
            )
        except (ValueError, KeyError, InvalidOperation):
            error("Save file is damaged. Starting with a new account.")
            return cls()


# ----------------------------------------------------------------------
# Input helpers
# ----------------------------------------------------------------------
def parse_amount(text: str) -> Decimal:
    """Turn text into a Decimal rounded to 2 places. Raises InvalidAmountError."""
    raw = text.strip().replace(",", "")
    try:
        amount = Decimal(raw)
    except InvalidOperation:
        raise InvalidAmountError("Please enter a valid number.") from None

    if not amount.is_finite():  # rejects "nan" and "infinity"
        raise InvalidAmountError("Please enter a valid number.")

    return amount.quantize(CENT, rounding=ROUND_HALF_UP)


def ask_amount(prompt: str) -> Decimal:
    """Read an amount from the terminal."""
    return parse_amount(input(prompt))


# ----------------------------------------------------------------------
# Screens
# ----------------------------------------------------------------------
def show_menu() -> None:
    print()
    box("PYTHON BANK")
    print(f"  {Style.BOLD}1{Style.RESET}  Show balance")
    print(f"  {Style.BOLD}2{Style.RESET}  Deposit")
    print(f"  {Style.BOLD}3{Style.RESET}  Withdraw")
    print(f"  {Style.BOLD}4{Style.RESET}  Transaction history")
    print(f"  {Style.BOLD}5{Style.RESET}  Clear history")
    print(f"  {Style.BOLD}6{Style.RESET}  Exit")
    print(f"{Style.DIM}{'─' * WIDTH}{Style.RESET}")


def show_balance(account: Account) -> None:
    print(f"\n  Current balance: {Style.BOLD}{Style.GREEN}"
          f"{money(account.balance)}{Style.RESET}")


def show_history(account: Account) -> None:
    if not account.history:
        print(f"\n{Style.YELLOW}  No transactions yet.{Style.RESET}")
        return

    print(f"\n{Style.BOLD}  {'Date':<17}{'Type':<10}{'Amount':>13}"
          f"{'Balance':>14}{Style.RESET}")
    print(f"{Style.DIM}  {'─' * (WIDTH + 10)}{Style.RESET}")

    for t in account.history[-HISTORY_LIMIT:]:
        is_deposit = t.kind == "deposit"
        color = Style.GREEN if is_deposit else Style.RED
        sign = "+" if is_deposit else "-"
        amount_text = f"{sign}{t.amount:,.2f}"
        print(f"  {t.timestamp:<17}{color}{t.kind.capitalize():<10}"
              f"{amount_text:>13}{Style.RESET}{t.balance_after:>14,.2f}")

    if len(account.history) > HISTORY_LIMIT:
        print(f"{Style.DIM}  Showing the last {HISTORY_LIMIT} of "
              f"{len(account.history)} transactions.{Style.RESET}")


def handle_clear_history(account: Account) -> None:
    answer = input("  Delete ALL history? Your balance will not change (y/n): ")
    if answer.strip().lower() == "y":
        account.clear_history()
        account.save()
        success("History cleared.")
    else:
        print("  Cancelled.")


def unlock(account: Account) -> bool:
    """Ask for the PIN (if one is set). Allows 3 tries."""
    if not account.has_pin:
        return True
    for attempt in range(3):
        if account.check_pin(getpass.getpass("  Enter your PIN: ")):
            return True
        if attempt < 2:
            error(f"Wrong PIN. {2 - attempt} attempt(s) left.")
    return False


def handle_deposit(account: Account) -> None:
    amount = ask_amount("  Amount to deposit: ")
    account.deposit(amount)
    account.save()
    success(f"Deposited {money(amount)}. New balance: {money(account.balance)}")


def handle_withdraw(account: Account) -> None:
    amount = ask_amount("  Amount to withdraw: ")
    account.withdraw(amount)
    account.save()
    success(f"Withdrew {money(amount)}. New balance: {money(account.balance)}")


# ----------------------------------------------------------------------
# Main loop
# ----------------------------------------------------------------------
def main() -> None:
    setup_terminal()
    account = Account.load()

    if not unlock(account):
        print("Too many wrong attempts. Goodbye.")
        return

    actions = {
        "1": show_balance,
        "2": handle_deposit,
        "3": handle_withdraw,
        "4": show_history,
        "5": handle_clear_history,
    }

    while True:
        show_menu()
        choice = input("  Enter your choice (1-6): ").strip()

        if choice == "6":
            break

        action = actions.get(choice)
        if action is None:
            error("That is not a valid choice.")
            continue

        try:
            action(account)
        except BankError as e:
            error(str(e))

    print(f"\n{Style.CYAN}Thank you! Have a nice day.{Style.RESET}\n")


if __name__ == "__main__":
    try:
        main()
    except (KeyboardInterrupt, EOFError):
        print("\n\nGoodbye!")