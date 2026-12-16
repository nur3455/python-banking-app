# 🏦 Python Banking Program

A clean, dependency-free banking app written in Python, with both a
window (Tkinter) version and a terminal version.
Built as a learning project to practice functions, classes, error handling,
and file storage.

## ✨ Features

- Deposit and withdraw money
- Exact decimal math using `Decimal` (no floating-point errors)
- Transaction history with date, type, amount, and balance
- Delete one, several, or all history entries (the balance never changes)
- PIN login: PINs are stored as salted PBKDF2 hashes, never as plain text, and
  3 wrong tries lock the login screen for 30 seconds
- Dark and light themes (your choice is remembered)
- Automatic saving to `account.json`, so your data stays after you exit
- Two interfaces: a modern window (Tkinter) with dark and light themes, and a colored terminal menu
- Safe input handling: bad input never crashes the program

## 🚀 Getting Started

**Requirements:** Python 3.9 or newer. No extra packages needed.

```bash
git clone https://github.com/nur3455/python-banking-app.git
cd python-banking-app
python banking_gui.py   # window version (recommended)
python banking.py       # terminal version
```

On Windows you can also just double-click `banking_gui.py`.
Both versions share the same logic and the same `account.json` save file.

> If you get `No module named 'tkinter'` on Linux, run `sudo apt install python3-tk`.

## 🖥️ Preview (terminal version)

```
╔══════════════════════════════════════════╗
║               PYTHON BANK                ║
╚══════════════════════════════════════════╝
  1  Show balance
  2  Deposit
  3  Withdraw
  4  Transaction history
  5  Clear history
  6  Exit
────────────────────────────────────────────
```

## 🧱 How the code is organized

| Part | Purpose |
|------|---------|
| `Account` | Holds the balance and history. Handles deposit, withdraw, PIN, save, and load. |
| `Transaction` | One record in the history. |
| `BankError` and subclasses | Clear custom errors, such as `InsufficientFundsError`. |
| `set_pin()` / `check_pin()` | Secure PIN hashing with a random salt. |
| `parse_amount()` | Turns text into a safe, rounded `Decimal` amount. |
| `main()` | The terminal menu loop. |
| `BankApp` (`banking_gui.py`) | The Tkinter window that uses the same `Account`. |

## 🎓 Concepts practiced

- Functions and modules
- Classes and dataclasses
- Custom exceptions with `try` / `except`
- `Decimal` for money
- JSON file reading and writing
- Hashing (`hashlib`, `hmac`, `secrets`) for safe PIN storage
- GUI programming with Tkinter
- Type hints

## 🔮 Ideas for the future

- Multiple accounts
- Money transfer between accounts
- Unit tests with `pytest`
- A web version with Flask

## 🔐 About the PIN

Manage your PIN in the window app (⚙ button: set, change, remove, lock now).
The terminal version asks for the PIN too, if one is set.
This is a learning project, so it is not meant to protect real money.

## 📄 License

MIT

⭐ If you like this project, consider giving the repository a star!
