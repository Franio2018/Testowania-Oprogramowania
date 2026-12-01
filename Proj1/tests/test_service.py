"""Testy CRUD na poziomie serwisu bankowego (logika biznesowa + walidacja)."""
from decimal import Decimal

import pytest

from bank import AccountNotFoundError, BankError, InsufficientFundsError, ValidationError
from bank.service import to_cents


# ===================== CREATE =====================
class TestOpenAccount:
    def test_open_account_defaults(self, bank):
        acc = bank.open_account("Anna Nowak")
        assert acc.owner_name == "Anna Nowak"
        assert acc.balance_cents == 0
        assert acc.account_number.startswith("PL") and len(acc.account_number) == 28

    def test_open_account_with_initial_deposit(self, bank):
        acc = bank.open_account("Anna", "150.50")
        assert acc.balance == Decimal("150.50")
        history = bank.history(acc.id)
        assert len(history) == 1 and history[0].type == "DEPOSIT" and history[0].amount_cents == 15050

    def test_open_account_zero_deposit_creates_no_transaction(self, bank):
        acc = bank.open_account("Anna", "0")
        assert bank.history(acc.id) == []

    def test_open_account_strips_owner_name(self, bank):
        assert bank.open_account("  Anna  ").owner_name == "Anna"

    def test_open_account_numbers_are_unique(self, bank):
        numbers = {bank.open_account(f"K{i}").account_number for i in range(50)}
        assert len(numbers) == 50

    @pytest.mark.parametrize("name", ["", "   ", None, 123, "x" * 101])
    def test_open_account_invalid_owner(self, bank, name):
        with pytest.raises(ValidationError):
            bank.open_account(name)
        assert bank.list_accounts() == []

    @pytest.mark.parametrize("amount", ["-10", "abc", "1.001", "NaN"])
    def test_open_account_invalid_deposit_creates_nothing(self, bank, amount):
        with pytest.raises(ValidationError):
            bank.open_account("Anna", amount)
        assert bank.list_accounts() == []


# ===================== READ =====================
class TestReadAccount:
    def test_get_account(self, bank):
        acc = bank.open_account("Anna", "10")
        assert bank.get_account(acc.id) == acc

    def test_get_account_missing(self, bank):
        with pytest.raises(AccountNotFoundError):
            bank.get_account(999)

    def test_get_account_by_number(self, bank):
        acc = bank.open_account("Anna")
        assert bank.get_account_by_number(acc.account_number) == acc

    def test_get_account_by_number_missing(self, bank):
        with pytest.raises(AccountNotFoundError):
            bank.get_account_by_number("PL000")

    def test_list_accounts(self, bank):
        a, b = bank.open_account("A"), bank.open_account("B")
        assert bank.list_accounts() == [a, b]

    def test_history_missing_account(self, bank):
        with pytest.raises(AccountNotFoundError):
            bank.history(999)

    def test_history_records_operations_in_order(self, bank):
        acc = bank.open_account("A", "100")
        bank.withdraw(acc.id, "30")
        bank.deposit(acc.id, "5")
        assert [(t.type, t.amount_cents) for t in bank.history(acc.id)] == [
            ("DEPOSIT", 10000), ("WITHDRAWAL", 3000), ("DEPOSIT", 500)]


# ===================== UPDATE =====================
class TestRenameOwner:
    def test_rename(self, bank):
        acc = bank.open_account("Stary")
        assert bank.rename_owner(acc.id, "Nowy").owner_name == "Nowy"
        assert bank.get_account(acc.id).owner_name == "Nowy"

    def test_rename_missing_account(self, bank):
        with pytest.raises(AccountNotFoundError):
            bank.rename_owner(999, "X")

    def test_rename_invalid_name_keeps_old(self, bank):
        acc = bank.open_account("Stary")
        with pytest.raises(ValidationError):
            bank.rename_owner(acc.id, "  ")
        assert bank.get_account(acc.id).owner_name == "Stary"


class TestDeposit:
    def test_deposit_increases_balance(self, bank):
        acc = bank.open_account("A", "10")
        assert bank.deposit(acc.id, "2.50").balance == Decimal("12.50")

    def test_deposit_accepts_int_and_decimal(self, bank):
        acc = bank.open_account("A")
        bank.deposit(acc.id, 5)
        bank.deposit(acc.id, Decimal("0.01"))
        assert bank.get_account(acc.id).balance_cents == 501

    @pytest.mark.parametrize("amount", ["0", "-1", "abc", "0.001", "Infinity"])
    def test_deposit_invalid_amount(self, bank, amount):
        acc = bank.open_account("A", "10")
        with pytest.raises(ValidationError):
            bank.deposit(acc.id, amount)
        assert bank.get_account(acc.id).balance_cents == 1000
        assert len(bank.history(acc.id)) == 1

    def test_deposit_missing_account(self, bank):
        with pytest.raises(AccountNotFoundError):
            bank.deposit(999, "10")


class TestWithdraw:
    def test_withdraw_decreases_balance(self, bank):
        acc = bank.open_account("A", "100")
        assert bank.withdraw(acc.id, "40.25").balance == Decimal("59.75")

    def test_withdraw_whole_balance(self, bank):
        acc = bank.open_account("A", "100")
        assert bank.withdraw(acc.id, "100").balance_cents == 0

    def test_withdraw_insufficient_funds(self, bank):
        acc = bank.open_account("A", "10")
        with pytest.raises(InsufficientFundsError):
            bank.withdraw(acc.id, "10.01")
        assert bank.get_account(acc.id).balance_cents == 1000

    def test_withdraw_invalid_amount(self, bank):
        acc = bank.open_account("A", "10")
        with pytest.raises(ValidationError):
            bank.withdraw(acc.id, "-5")

    def test_withdraw_missing_account(self, bank):
        with pytest.raises(AccountNotFoundError):
            bank.withdraw(999, "1")


class TestTransfer:
    def test_transfer_moves_money(self, bank):
        a, b = bank.open_account("A", "100"), bank.open_account("B", "5")
        bank.transfer(a.id, b.id, "30")
        assert bank.get_account(a.id).balance == Decimal("70")
        assert bank.get_account(b.id).balance == Decimal("35")

    def test_transfer_records_both_sides(self, bank):
        a, b = bank.open_account("A", "100"), bank.open_account("B")
        bank.transfer(a.id, b.id, "30")
        assert bank.history(a.id)[-1].type == "TRANSFER_OUT"
        assert bank.history(b.id)[-1].type == "TRANSFER_IN"

    def test_transfer_total_money_is_conserved(self, bank):
        a, b = bank.open_account("A", "100"), bank.open_account("B", "50")
        bank.transfer(a.id, b.id, "12.34")
        bank.transfer(b.id, a.id, "0.01")
        assert sum(acc.balance_cents for acc in bank.list_accounts()) == 15000

    def test_transfer_insufficient_funds_changes_nothing(self, bank):
        a, b = bank.open_account("A", "10"), bank.open_account("B")
        with pytest.raises(InsufficientFundsError):
            bank.transfer(a.id, b.id, "20")
        assert bank.get_account(a.id).balance_cents == 1000
        assert bank.get_account(b.id).balance_cents == 0
        assert bank.history(b.id) == []

    def test_transfer_to_same_account(self, bank):
        a = bank.open_account("A", "10")
        with pytest.raises(ValidationError):
            bank.transfer(a.id, a.id, "1")

    def test_transfer_to_missing_account(self, bank):
        a = bank.open_account("A", "10")
        with pytest.raises(AccountNotFoundError):
            bank.transfer(a.id, 999, "1")
        assert bank.get_account(a.id).balance_cents == 1000

    def test_transfer_is_atomic_on_db_error(self, bank, conn):
        """Jeśli zapis drugiej strony przelewu się nie uda, cała operacja jest wycofywana."""
        a, b = bank.open_account("A", "100"), bank.open_account("B")
        conn.execute("""CREATE TRIGGER fail_in BEFORE INSERT ON transactions
                        WHEN NEW.type = 'TRANSFER_IN'
                        BEGIN SELECT RAISE(ABORT, 'simulated failure'); END""")
        with pytest.raises(Exception, match="simulated failure"):
            bank.transfer(a.id, b.id, "30")
        assert bank.get_account(a.id).balance_cents == 10000
        assert bank.get_account(b.id).balance_cents == 0
        assert len(bank.history(a.id)) == 1


# ===================== DELETE =====================
class TestCloseAccount:
    def test_close_empty_account(self, bank):
        acc = bank.open_account("A")
        bank.close_account(acc.id)
        with pytest.raises(AccountNotFoundError):
            bank.get_account(acc.id)
        assert bank.list_accounts() == []

    def test_close_account_with_balance_is_rejected(self, bank):
        acc = bank.open_account("A", "0.01")
        with pytest.raises(BankError):
            bank.close_account(acc.id)
        assert bank.get_account(acc.id).balance_cents == 1

    def test_close_after_withdrawing_everything(self, bank):
        acc = bank.open_account("A", "50")
        bank.withdraw(acc.id, "50")
        bank.close_account(acc.id)
        assert bank.list_accounts() == []

    def test_close_missing_account(self, bank):
        with pytest.raises(AccountNotFoundError):
            bank.close_account(999)

    def test_close_does_not_affect_other_accounts(self, bank):
        a, b = bank.open_account("A"), bank.open_account("B", "1")
        bank.close_account(a.id)
        assert bank.list_accounts() == [b]


# ===================== pomocnicze =====================
@pytest.mark.parametrize("amount,expected", [("1", 100), ("0.01", 1), ("12.5", 1250), (3, 300), ("1e2", 10000)])
def test_to_cents_valid(amount, expected):
    assert to_cents(amount) == expected


# ===================== scenariusz end-to-end =====================
def test_full_crud_lifecycle(bank):
    acc = bank.open_account("Jan Kowalski", "200")                 # C
    assert bank.get_account(acc.id).balance == Decimal("200")      # R
    bank.rename_owner(acc.id, "Jan Nowak")                         # U
    bank.withdraw(acc.id, "200")                                   # U
    assert bank.get_account(acc.id).owner_name == "Jan Nowak"      # R
    bank.close_account(acc.id)                                     # D
    with pytest.raises(AccountNotFoundError):
        bank.get_account(acc.id)
