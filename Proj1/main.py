"""Prosty konsolowy interfejs serwisu bankowego."""
from bank import BankError, BankService, connect

MENU = """
=== Prosty Bank ===
1. Otwórz konto           (Create)
2. Lista kont             (Read)
3. Szczegóły i historia   (Read)
4. Zmień właściciela      (Update)
5. Wpłata                 (Update)
6. Wypłata                (Update)
7. Przelew                (Update)
8. Zamknij konto          (Delete)
0. Wyjście
"""


def print_account(acc) -> None:
    print(f"[{acc.id}] {acc.account_number} | {acc.owner_name} | saldo: {acc.balance:.2f} PLN")


def main() -> None:
    bank = BankService(connect("bank.db"))
    while True:
        print(MENU)
        choice = input("Wybór: ").strip()
        try:
            if choice == "1":
                acc = bank.open_account(input("Właściciel: "), input("Wpłata początkowa [0]: ") or "0")
                print("Utworzono:")
                print_account(acc)
            elif choice == "2":
                for acc in bank.list_accounts():
                    print_account(acc)
            elif choice == "3":
                acc_id = int(input("ID konta: "))
                print_account(bank.get_account(acc_id))
                for t in bank.history(acc_id):
                    print(f"   {t.created_at}  {t.type:<13} {t.amount_cents / 100:.2f} PLN")
            elif choice == "4":
                print_account(bank.rename_owner(int(input("ID konta: ")), input("Nowy właściciel: ")))
            elif choice == "5":
                print_account(bank.deposit(int(input("ID konta: ")), input("Kwota: ")))
            elif choice == "6":
                print_account(bank.withdraw(int(input("ID konta: ")), input("Kwota: ")))
            elif choice == "7":
                bank.transfer(int(input("Z konta (ID): ")), int(input("Na konto (ID): ")), input("Kwota: "))
                print("Przelew wykonany.")
            elif choice == "8":
                bank.close_account(int(input("ID konta: ")))
                print("Konto zamknięte.")
            elif choice == "0":
                break
            else:
                print("Nieznana opcja.")
        except (BankError, ValueError) as e:
            print(f"Błąd: {e}")


if __name__ == "__main__":
    main()
