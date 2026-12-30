# York YKF 0.4.0-rc.3

## Zakres zmian

- Dodawanie urządzenia, start i odzyskanie komunikacji odczytują 0–6, 7–9 oraz 11–12 oddzielnie. Rejestr 10 jest pomijany nawet po wyłączeniu skrótu.
- W zwykłym cyklu 0–6 jest odczytywane co 30 s, a 7–9 i 11–12 co 300 s przy domyślnych ustawieniach. Zmiana trybu, funkcji lub nastaw w rejestrze 2 powoduje dodatkową kontrolę 11–12. Niezgodność nastaw włącza częstszą kontrolę stref do przeładowania.
- Przed zmianą nastawy wody CO integracja odczytuje 0–6, 11–12 i limity. Potwierdzenie po zapisie obejmuje tylko zapisany zakres. Zmiana trybu CO przez FC16 nadal sprawdza oba słowa i sąsiednie bity. Zapisy nie są ponawiane.
- Podgląd, łączenie kliknięć i interwały pozostają bez zmian. Pole diagnostyczne 0_12 składa się z ostatnich próbek, a pozycja 10 ma wartość null. Po zapisie rejestru 11 lub 12 starsza próbka rejestru 2 może chwilowo wskazywać poprzednią wartość.

## Próba porównawcza

1. Zapisz diagnostykę RC2, wykonaj kopię zapasową i zachowaj ustawienia. Zastąp tylko katalog /config/custom_components/york_ykf katalogiem z ZIP. Zrestartuj HA. Aby wrócić, przywróć RC2 i ponownie uruchom HA.
2. Zachowaj 30/15/300 s, limit 2 s i podgląd zgodnie z dotychczasową konfiguracją. Sprawdź odczyty na panelu. Jeśli sterowanie jest aktywne, sprawdź ręczną zmianę CO o 1°C w dozwolonym zakresie i powrót.
3. Po 30–60 minutach porównaj requests_by_block i timeouts_by_block. Nie powinno być 0:13. Zwróć uwagę na 0:7, 7:3, 11:2, 11:1 i ewentualnie 4:1. Zapisz last_target_ms po każdej zmianie, bo pokazuje tylko ostatni wynik. Powtórz próbę na drugiej instalacji.
