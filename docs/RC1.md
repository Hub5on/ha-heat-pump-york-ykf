# York YKF 0.4.0-rc.1

## Najważniejsze zmiany

- Odczyty FC03 mają osobny limit czasu. Po utracie odpowiedzi klient zamyka sesję TCP. Integracja ponawia tylko odczyt. Wyjątki 6, 10 i 11 mogą być ponowione w tej samej sesji.
- Włączenie ręcznej regulacji wodnej przez climate i switch sprawdza aktualny zakres również przy niezmienionym trybie. Wyłączenie pozostaje możliwe.
- Odczyt po zapisie sprawdza również znane sąsiednie bity rejestrów 0 i 5 oraz obie strefy w rejestrze 6. Przy rozbieżności sprawdź panel. Nie ma automatycznego cofania ani powtarzania zapisu.
- Zmiana temperatury CWU wymaga potwierdzenia BIT2. Przełączniki nieobsługiwanej strefy drugiej, regulacji pokojowej i recyrkulacji są niedostępne.
- Ustawienie z HA nie przesuwa terminu kolejnego odczytu telemetrii. Nowe encje diagnostyczne są domyślnie wyłączone. Zachowano identyfikatory encji z beta.3.

## Instalacja i powrót

1. Pobierz diagnostykę beta.3 i wykonaj kopię zapasową. Zanotuj opcje. Na czas pierwszego testu wyłącz automatyzacje sterujące pompą oraz zapis w opcjach integracji.
2. Rozpakuj paczkę do katalogu tymczasowego. Zastąp tylko katalog `/config/custom_components/york_ykf` jego odpowiednikiem z paczki. Po operacji manifest musi być bezpośrednio w tym katalogu. Zrestartuj HA. Nie usuwaj wpisu urządzenia.
3. Potwierdź wersję w diagnostyce, dostępność encji i zgodność odczytów z panelem. Aktualizacja zachowuje opcje, w tym wcześniejszą zgodę na sterowanie.
4. Aby wrócić, przywróć poprzedni katalog z kopii lub pobierz ponownie 0.4.0-beta.3 z HACS i zrestartuj HA. Sprawdź opcje przed ponownym włączeniem automatyzacji.

## Porównanie dwóch instalacji

Najpierw testuj jedną instalację. Zachowaj ustawienia USR i interwały 5/15/60 s. Nie zmieniaj jednocześnie kilku parametrów. Pobierz diagnostykę po godzinie i po 24 h. Jeżeli przy 2 s nadal występują błędy, zapisz diagnostykę przed zmianą i powtórz test z limitem 5 s. Porównuj podobne okresy na tej samej pompie. Przeładowanie zeruje liczniki.

| Pomiar | Interpretacja |
|---|---|
| read_requests, read_attempts | Odczyty logiczne oraz próby wywołania FC03. Błąd zestawienia TCP może poprzedzać wysłanie zapytania. |
| read_success_percent | Udane odczyty / zakończone odczyty, także po ponowieniu. |
| recovered_reads, read_failures | Ile odczytów odzyskano i ile ostatecznie się nie udało. |
| connect_failures, read_timeouts, errors_by_register | Rozdzielenie błędów połączenia, braku odpowiedzi i adresów początkowych. |
| last_success_utc | Czas ostatniego pojedynczego odczytu. Pełną gotowość potwierdza last_update_success. |
| fresh_blocks_on_partial_update | Przy częściowym wyniku tylko wymienione bloki są świeże. Pozostałe wartości w diagnostyce pochodzą z pamięci. |

Na pierwszej instalacji porównaj TBT1 i brak CWU. Na drugiej porównaj T5, tryb CO i CWU z panelem. Po potwierdzeniu danych sprawdź pojedynczą zmianę nastawy w zakresie, jej przywrócenie i brak zmian sąsiednich funkcji. Przy przerwie w komunikacji potwierdź blokadę zapisów i pełny odczyt po powrocie. Nie odłączaj zasilania pompy. Powtórz na drugiej instalacji po udanym teście pierwszej.

Przed stabilnym wydaniem sprawdź 48–72 h pracy, brak niezamierzonych zapisów i duplikatów, błędy komunikacji na godzinę oraz wyniki pytest, Hassfest i HACS dla kandydata. Znane ograniczenia interpretacji T1, energii cieplnej i aktywności CO podczas zezwolenia CWU opisuje README. Wersja RC nie usuwa awarii sieci.
