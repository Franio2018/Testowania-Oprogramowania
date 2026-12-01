# Prosty Bank – testy operacji CRUD

Prosty serwis bankowy w Pythonie z bazą SQLite oraz testami operacji CRUD w **pytest**.

## Struktura

```
bank/
  database.py     # połączenie z SQLite + schemat (tabele accounts, transactions)
  models.py       # dataclassy Account, Transaction
  repository.py   # CRUD bezpośrednio na bazie (SQL)
  service.py      # logika biznesowa: walidacja, wpłaty/wypłaty, przelewy
main.py           # konsolowy interfejs aplikacji
tests/
  conftest.py         # fixture'y - każdy test dostaje świeżą bazę ":memory:"
  test_repository.py  # testy CRUD warstwy bazy danych
  test_service.py     # testy CRUD warstwy serwisu + walidacja + scenariusz E2E
```

## Baza danych

SQLite (plik `bank.db`, w testach baza w pamięci):

| Tabela         | Kolumny                                                                 |
|----------------|-------------------------------------------------------------------------|
| `accounts`     | id, account_number (UNIQUE), owner_name, balance_cents (CHECK >= 0), created_at |
| `transactions` | id, account_id (FK, ON DELETE CASCADE), type, amount_cents (CHECK > 0), created_at |

Kwoty przechowywane są w groszach (INTEGER), żeby uniknąć błędów zaokrągleń float.

## Operacje CRUD

| Operacja | Serwis (`BankService`)                                   |
|----------|----------------------------------------------------------|
| Create   | `open_account` (+ opcjonalna wpłata początkowa)          |
| Read     | `get_account`, `get_account_by_number`, `list_accounts`, `history` |
| Update   | `rename_owner`, `deposit`, `withdraw`, `transfer` (atomowy) |
| Delete   | `close_account` (tylko przy saldzie 0)                   |

## Uruchomienie

```bash
pip install -r requirements.txt
python main.py                      # aplikacja
python -m pytest -v                 # testy
python -m pytest --cov=bank         # testy + pokrycie kodu
```
