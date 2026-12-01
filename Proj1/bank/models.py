"""Modele danych."""
from dataclasses import dataclass
from decimal import Decimal


@dataclass(frozen=True)
class Account:
    id: int
    account_number: str
    owner_name: str
    balance_cents: int
    created_at: str

    @property
    def balance(self) -> Decimal:
        return Decimal(self.balance_cents) / 100


@dataclass(frozen=True)
class Transaction:
    id: int
    account_id: int
    type: str
    amount_cents: int
    created_at: str
