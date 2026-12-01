import pytest

from bank import BankService, connect
from bank.repository import AccountRepository, TransactionRepository


@pytest.fixture
def conn():
    """Świeża baza w pamięci dla każdego testu - testy są od siebie niezależne."""
    c = connect(":memory:")
    yield c
    c.close()


@pytest.fixture
def bank(conn):
    return BankService(conn)


@pytest.fixture
def account_repo(conn):
    return AccountRepository(conn)


@pytest.fixture
def tx_repo(conn):
    return TransactionRepository(conn)
