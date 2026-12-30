# York YKF 0.4.0-rc.2

## Test na pompie

1. Zapisz diagnostykę RC1 i wykonaj kopię zapasową. Na czas pierwszego testu wyłącz automatyzacje sterujące. Zastąp katalog `/config/custom_components/york_ykf` katalogiem z ZIP i zrestartuj HA. Nie usuwaj urządzenia. Aby wrócić, przywróć katalog RC1 i ponownie uruchom HA.
2. Ustaw 30/15/300 s i limit 2 s. Istniejące ustawienia mają pierwszeństwo. Włącz krótszy odczyt. Po 30–60 minutach pobierz diagnostykę, następnie powtórz z wyłączoną opcją przez podobny czas. Przeładowanie zeruje liczniki. Porównuj te same okresy pracy na jednej pompie.
3. Porównaj `requests_by_block` (odczyty logiczne) i `timeouts_by_block` (pojedyncze próby) dla `0:7` oraz `0:13`. Pole `short_disabled_reason` wskazuje powód wyłączenia skrótu do końca sesji. Bez pełnego odczytu wartości 7–12 w diagnostyce są zapamiętaną próbką. Tryb krótki zakłada zgodność nastaw z rejestrem 2. Jeśli panel pokazuje inne wartości, wyłącz skrót.
4. Podgląd nastawy jest domyślnie wyłączony. Jeśli używasz automatyzacji odczytujących atrybut temperature encji climate, najpierw przełącz je na potwierdzone sensory lub confirmed_temperature (°C). Po włączeniu podglądu karta może pokazać wartość przed jej przyjęciem przez sterownik. Przy utracie odpowiedzi sprawdź stan na panelu. Wyłączenie podglądu przywraca wyświetlanie wyłącznie potwierdzonych nastaw.
5. Przy włączonym sterowaniu i prawidłowych wskazaniach zmień ręczną nastawę CO o 1°C, sprawdź panel i przywróć wartość. Sprawdź również szybkie kliknięcia w obrębie dopuszczalnego zakresu. Funkcja dotyczy climate. Polecenia wysłane już do pompy nie są anulowane. Sprawdź, czy CWU i tryb pozostały bez zmian.

## Diagnostyka

- last_target_ms obejmuje czas od ostatniego żądania temperatury climate do sukcesu wraz z oczekiwaniem 400 ms.
- last_command_ms mierzy ostatnią udaną obsługę komendy bez okna łączenia kliknięć. Oba czasy obejmują też przypadek, gdy nastawa była już prawidłowa.
- coalesced_targets zlicza żądania zastąpione podczas okna oczekiwania.
- Dla temperatury CO wykorzystywana jest aktualna kopia 210–211 do czasu kolejnego odczytu konfiguracji. Pozwolenie na zmianę zależy od świeżych nastaw i limitów. Zapisy nie są ponawiane.
- Przed wydaniem stabilnym sprawdź obie pompy, ciągłość pracy przez 48–72 h, HACS, Hassfest i testy na docelowym commicie.
