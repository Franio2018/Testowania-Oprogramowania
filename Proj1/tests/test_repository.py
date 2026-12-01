"""Testy CRUD na poziomie repozytorium (bezpośrednio na bazie danych)."""
import sqlite3

import pytest


class TestCreate:
    def test_create_returns_account_with_id(self, account_repo):
        acc = account_repo.create("PL001", "Jan Kowalski", 1000)
        assert acc.id is not None
        assert acc.account_number == "PL001"
        assert acc.owner_name == "Jan Kowalski"
        assert acc.balance_cents == 1000
        assert acc.created_at

    def test_create_persists_row_in_db(self, account_repo, conn):
        acc = account_repo.create("PL001", "Jan")
        row = conn.execute("SELECT * FROM accounts WHERE id = ?", (acc.id,)).fetchone()
        assert row["owner_name"] == "Jan"

    def test_create_assigns_unique_incrementing_ids(self, account_repo):
        a = account_repo.create("PL001", "A")
        b = account_repo.create("PL002", "B")
        assert b.id > a.id

    def test_create_duplicate_account_number_fails(self, account_repo):
        account_repo.create("PL001", "A")
        with pytest.raises(sqlite3.IntegrityError):
            account_repo.create("PL001", "B")

    def test_create_negative_balance_violates_constraint(self, account_repo):
        with pytest.raises(sqlite3.IntegrityError):
            account_repo.create("PL001", "A", -1)

    def test_create_transaction(self, account_repo, tx_repo):
        acc = account_repo.create("PL001", "A")
        tx = tx_repo.create(acc.id, "DEPOSIT", 500)
        assert tx.account_id == acc.id and tx.type == "DEPOSIT" and tx.amount_cents == 500

    def test_create_transaction_for_missing_account_fails(self, tx_repo):
        with pytest.raises(sqlite3.IntegrityError):
            tx_repo.create(999, "DEPOSIT", 500)

    def test_create_transaction_invalid_type_fails(self, account_repo, tx_repo):
        acc = account_repo.create("PL001", "A")
        with pytest.raises(sqlite3.IntegrityError):
            tx_repo.create(acc.id, "STEAL", 500)


class TestRead:
    def test_get_by_id(self, account_repo):
        created = account_repo.create("PL001", "A", 100)
        assert account_repo.get_by_id(created.id) == created

    def test_get_by_id_missing_returns_none(self, account_repo):
        assert account_repo.get_by_id(12345) is None

    def test_get_by_number(self, account_repo):
        created = account_repo.create("PL001", "A")
        assert account_repo.get_by_number("PL001") == created

    def test_get_by_number_missing_returns_none(self, account_repo):
        assert account_repo.get_by_number("NOPE") is None

    def test_list_all_empty(self, account_repo):
        assert account_repo.list_all() == []

    def test_list_all_returns_all_in_order(self, account_repo):
        a = account_repo.create("PL001", "A")
        b = account_repo.create("PL002", "B")
        c = account_repo.create("PL003", "C")
        assert account_repo.list_all() == [a, b, c]

    def test_list_transactions_only_for_given_account(self, account_repo, tx_repo):
        a = account_repo.create("PL001", "A")
        b = account_repo.create("PL002", "B")
        tx_repo.create(a.id, "DEPOSIT", 1)
        tx_repo.create(b.id, "DEPOSIT", 2)
        tx_repo.create(a.id, "WITHDRAWAL", 1)
        assert [t.amount_cents for t in tx_repo.list_for_account(a.id)] == [1, 1]
        assert [t.type for t in tx_repo.list_for_account(a.id)] == ["DEPOSIT", "WITHDRAWAL"]


class TestUpdate:
    def test_update_owner(self, account_repo):
        acc = account_repo.create("PL001", "Stary")
        assert account_repo.update_owner(acc.id, "Nowy") is True
        assert account_repo.get_by_id(acc.id).owner_name == "Nowy"

    def test_update_owner_does_not_touch_other_fields(self, account_repo):
        acc = account_repo.create("PL001", "Stary", 700)
        account_repo.update_owner(acc.id, "Nowy")
        updated = account_repo.get_by_id(acc.id)
        assert (updated.account_number, updated.balance_cents, updated.created_at) == (
            acc.account_number, acc.balance_cents, acc.created_at)

    def test_update_only_affects_target_row(self, account_repo):
        a = account_repo.create("PL001", "A")
        b = account_repo.create("PL002", "B")
        account_repo.update_owner(a.id, "X")
        assert account_repo.get_by_id(b.id).owner_name == "B"

    def test_update_missing_returns_false(self, account_repo):
        assert account_repo.update_owner(999, "X") is False

    def test_update_balance(self, account_repo):
        acc = account_repo.create("PL001", "A", 100)
        assert account_repo.update_balance(acc.id, 250) is True
        assert account_repo.get_by_id(acc.id).balance_cents == 250

    def test_update_balance_negative_violates_constraint(self, account_repo):
        acc = account_repo.create("PL001", "A", 100)
        with pytest.raises(sqlite3.IntegrityError):
            account_repo.update_balance(acc.id, -5)


class TestDelete:
    def test_delete_removes_account(self, account_repo):
        acc = account_repo.create("PL001", "A")
        assert account_repo.delete(acc.id) is True
        assert account_repo.get_by_id(acc.id) is None

    def test_delete_missing_returns_false(self, account_repo):
        assert account_repo.delete(999) is False

    def test_delete_only_removes_target(self, account_repo):
        a = account_repo.create("PL001", "A")
        b = account_repo.create("PL002", "B")
        account_repo.delete(a.id)
        assert account_repo.list_all() == [b]

    def test_delete_twice_second_returns_false(self, account_repo):
        acc = account_repo.create("PL001", "A")
        account_repo.delete(acc.id)
        assert account_repo.delete(acc.id) is False

    def test_delete_cascades_transactions(self, account_repo, tx_repo, conn):
        acc = account_repo.create("PL001", "A")
        tx_repo.create(acc.id, "DEPOSIT", 100)
        account_repo.delete(acc.id)
        count = conn.execute("SELECT COUNT(*) FROM transactions WHERE account_id = ?", (acc.id,)).fetchone()[0]
        assert count == 0

    def test_deleted_number_can_be_reused(self, account_repo):
        acc = account_repo.create("PL001", "A")
        account_repo.delete(acc.id)
        assert account_repo.create("PL001", "B").owner_name == "B"
