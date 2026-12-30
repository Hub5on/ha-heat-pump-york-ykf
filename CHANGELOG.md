# Changelog

## 0.4.0

### Polski

- Integracja odczytuje nastawy w krótszych blokach i pomija rejestr 10. W testach z bramką USR-DR164 poprzedni odczyt całego zakresu 0–12 często kończył się brakiem odpowiedzi.
- Po zmianie temperatury CO lub CWU integracja sprawdza zapisane rejestry bez czekania na kolejny cykl odświeżania. Opcjonalny podgląd pokazuje wybraną temperaturę od razu.
- W diagnostyce można sprawdzić, które bloki nie odpowiedziały i ile odczytów wymagało ponowienia.

Aktualizacja z RC.3 zachowuje ustawienia. Zmieniliśmy opisy i dokumentację. Obsługa Modbus pozostała bez zmian.

### English

- Settings are read in shorter blocks that skip register 10. Reading registers 0–12 in one request caused frequent timeouts during testing with a USR-DR164 gateway.
- After a heating or DHW temperature change, the integration checks the written registers without waiting for the next poll. Optional target preview shows the requested temperature immediately.
- Diagnostics show which blocks timed out and how many reads needed a retry.

Upgrading from RC.3 keeps your settings. This release updates the documentation and option labels. Modbus behaviour is unchanged from RC.3.
