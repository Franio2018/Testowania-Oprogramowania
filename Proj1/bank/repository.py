"""Repozytorium - bezpośrednie operacje CRUD na tabelach bazy."""
import sqlite3
from typing import Optional

from .models import Account, Transaction


class AccountRepository:
    def __init__(self, conn: sqlite3.Connection):
        self.conn = conn

    # CREATE
    def create(self, account_number: str, owner_name: str, balance_cents: int = 0,
               commit: bool = True) -> Account:
        cur = self.conn.execute(
            "INSERT INTO accounts (account_number, owner_name, balance_cents) VALUES (?, ?, ?)",
            (account_number, owner_name, balance_cents),
        )
        if commit:
            self.conn.commit()
        return self.get_by_id(cur.lastrowid)

    # READ
    def get_by_id(self, account_id: int) -> Optional[Account]:
        row = self.conn.execute("SELECT * FROM accounts WHERE id = ?", (account_id,)).fetchone()
        return Account(**dict(row)) if row else None

    def get_by_number(self, account_number: str) -> Optional[Account]:
        row = self.conn.execute(
            "SELECT * FROM accounts WHERE account_number = ?", (account_number,)
        ).fetchone()
        return Account(**dict(row)) if row else None

    def list_all(self) -> list[Account]:
        rows = self.conn.execute("SELECT * FROM accounts ORDER BY id").fetchall()
        return [Account(**dict(r)) for r in rows]

    # UPDATE
    def update_owner(self, account_id: int, owner_name: str) -> bool:
        cur = self.conn.execute(
            "UPDATE accounts SET owner_name = ? WHERE id = ?", (owner_name, account_id)
        )
        self.conn.commit()
        return cur.rowcount == 1

    def update_balance(self, account_id: int, balance_cents: int, commit: bool = True) -> bool:
        cur = self.conn.execute(
            "UPDATE accounts SET balance_cents = ? WHERE id = ?", (balance_cents, account_id)
        )
        if commit:
            self.conn.commit()
        return cur.rowcount == 1

    # DELETE
    def delete(self, account_id: int) -> bool:
        cur = self.conn.execute("DELETE FROM accounts WHERE id = ?", (account_id,))
        self.conn.commit()
        return cur.rowcount == 1


class TransactionRepository:
    def __init__(self, conn: sqlite3.Connection):
        self.conn = conn

    def create(self, account_id: int, type_: str, amount_cents: int, commit: bool = True) -> Transaction:
        cur = self.conn.execute(
            "INSERT INTO transactions (account_id, type, amount_cents) VALUES (?, ?, ?)",
            (account_id, type_, amount_cents),
        )
        if commit:
            self.conn.commit()
        row = self.conn.execute("SELECT * FROM transactions WHERE id = ?", (cur.lastrowid,)).fetchone()
        return Transaction(**dict(row))

    def list_for_account(self, account_id: int) -> list[Transaction]:
        rows = self.conn.execute(
            "SELECT * FROM transactions WHERE account_id = ? ORDER BY id", (account_id,)
        ).fetchall()
        return [Transaction(**dict(r)) for r in rows]
