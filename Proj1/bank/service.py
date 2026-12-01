"""Logika biznesowa serwisu bankowego (walidacja + operacje CRUD)."""
import random
import sqlite3
from decimal import Decimal, InvalidOperation

from .models import Account, Transaction
from .repository import AccountRepository, TransactionRepository


class BankError(Exception):
    """Bazowy wyjątek serwisu."""


class AccountNotFoundError(BankError):
    pass


class InsufficientFundsError(BankError):
    pass


class ValidationError(BankError):
    pass


def to_cents(amount) -> int:
    """Zamienia kwotę (str/int/Decimal) na grosze. Odrzuca kwoty <= 0 i > 2 miejsc po przecinku."""
    try:
        value = Decimal(str(amount))
    except InvalidOperation:
        raise ValidationError(f"Nieprawidłowa kwota: {amount!r}")
    if not value.is_finite() or value <= 0:
        raise ValidationError("Kwota musi być dodatnia")
    if value.as_tuple().exponent < -2:
        raise ValidationError("Kwota może mieć maksymalnie 2 miejsca po przecinku")
    return int(value * 100)


def _is_zero(amount) -> bool:
    try:
        return Decimal(str(amount)) == 0
    except InvalidOperation:
        return False  # to_cents zgłosi właściwy błąd walidacji


class BankService:
    def __init__(self, conn: sqlite3.Connection):
        self.conn = conn
        self.accounts = AccountRepository(conn)
        self.transactions = TransactionRepository(conn)

    # ---------- CREATE ----------
    def open_account(self, owner_name: str, initial_deposit="0") -> Account:
        owner_name = self._validate_owner(owner_name)
        # walidacja kwoty PRZED utworzeniem konta, żeby nie zostawić "pustego" konta po błędzie
        cents = 0 if _is_zero(initial_deposit) else to_cents(initial_deposit)
        number = self._generate_account_number()
        with self.conn:
            account = self.accounts.create(number, owner_name, cents, commit=False)
            if cents:
                self.transactions.create(account.id, "DEPOSIT", cents, commit=False)
        return account

    # ---------- READ ----------
    def get_account(self, account_id: int) -> Account:
        account = self.accounts.get_by_id(account_id)
        if account is None:
            raise AccountNotFoundError(f"Konto o id={account_id} nie istnieje")
        return account

    def get_account_by_number(self, account_number: str) -> Account:
        account = self.accounts.get_by_number(account_number)
        if account is None:
            raise AccountNotFoundError(f"Konto {account_number} nie istnieje")
        return account

    def list_accounts(self) -> list[Account]:
        return self.accounts.list_all()

    def history(self, account_id: int) -> list[Transaction]:
        self.get_account(account_id)
        return self.transactions.list_for_account(account_id)

    # ---------- UPDATE ----------
    def rename_owner(self, account_id: int, new_owner: str) -> Account:
        new_owner = self._validate_owner(new_owner)
        if not self.accounts.update_owner(account_id, new_owner):
            raise AccountNotFoundError(f"Konto o id={account_id} nie istnieje")
        return self.get_account(account_id)

    def deposit(self, account_id: int, amount) -> Account:
        cents = to_cents(amount)
        account = self.get_account(account_id)
        with self.conn:  # transakcja: commit lub rollback
            self.accounts.update_balance(account_id, account.balance_cents + cents, commit=False)
            self.transactions.create(account_id, "DEPOSIT", cents, commit=False)
        return self.get_account(account_id)

    def withdraw(self, account_id: int, amount) -> Account:
        cents = to_cents(amount)
        account = self.get_account(account_id)
        if account.balance_cents < cents:
            raise InsufficientFundsError("Niewystarczające środki na koncie")
        with self.conn:
            self.accounts.update_balance(account_id, account.balance_cents - cents, commit=False)
            self.transactions.create(account_id, "WITHDRAWAL", cents, commit=False)
        return self.get_account(account_id)

    def transfer(self, from_id: int, to_id: int, amount) -> None:
        cents = to_cents(amount)
        if from_id == to_id:
            raise ValidationError("Nie można wykonać przelewu na to samo konto")
        source = self.get_account(from_id)
        target = self.get_account(to_id)
        if source.balance_cents < cents:
            raise InsufficientFundsError("Niewystarczające środki na koncie")
        with self.conn:
            self.accounts.update_balance(from_id, source.balance_cents - cents, commit=False)
            self.accounts.update_balance(to_id, target.balance_cents + cents, commit=False)
            self.transactions.create(from_id, "TRANSFER_OUT", cents, commit=False)
            self.transactions.create(to_id, "TRANSFER_IN", cents, commit=False)

    # ---------- DELETE ----------
    def close_account(self, account_id: int) -> None:
        account = self.get_account(account_id)
        if account.balance_cents != 0:
            raise BankError("Nie można zamknąć konta z niezerowym saldem")
        self.accounts.delete(account_id)

    # ---------- pomocnicze ----------
    @staticmethod
    def _validate_owner(name: str) -> str:
        if not isinstance(name, str) or not name.strip():
            raise ValidationError("Nazwa właściciela nie może być pusta")
        name = name.strip()
        if len(name) > 100:
            raise ValidationError("Nazwa właściciela jest za długa (max 100 znaków)")
        return name

    def _generate_account_number(self) -> str:
        while True:
            number = "PL" + "".join(random.choices("0123456789", k=26))
            if self.accounts.get_by_number(number) is None:
                return number
