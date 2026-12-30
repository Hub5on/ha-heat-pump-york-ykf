# York YKF Heat Pump for Home Assistant

[English](#english) | [Polski](#polski)

**0.4.0-rc.3 — release candidate / wersja do testów**

## English

Local monitoring and optional control of compatible York YKF monoblock heat pumps through a Modbus TCP-to-RTU gateway. No cloud account is required.

### Installation

Add `Hub5on/ha-heat-pump-york-ykf` as a custom Integration repository in HACS, install, restart Home Assistant and add **York YKF Heat Pump** in Devices & services. For manual installation copy `custom_components/york_ykf` into your HA custom_components directory.

Configure host, TCP port (default 8899) and Modbus Unit ID (default 1; match the actual controller). Configure the gateway for Modbus TCP, with the controller's RTU serial settings. See the model's service manual. Keep the gateway on a trusted local network; do not expose Modbus to the internet.

### Control and compatibility

- New installations start with writes disabled. Upgrades keep existing options. Compare temperatures, operating mode, flags and controller limits against the wired controller before enabling writes via the integration's options.
- DHW on/off and setpoint control require a separate explicit confirmation of register 0 bit 2: observe the raw power flags while manually toggling DHW on the wired controller and verify that no other zone is affected. Without confirmation, the DHW switch is unavailable and its climate mode is unknown.
- Temperature writes use current device limits (registers 201–208), with correct zone byte selection and room temperature x2 scaling. Manual CO setpoints are blocked in Auto or with the corresponding weather curve enabled. Set mode separately before temperature. If the existing target is incompatible with a new heating/cooling mode, change mode on the physical controller.
- CO mode/enable uses one FC16 transaction (registers 0–1). If unsupported, use the wired controller; no automatic fallback or rollback. The unit may still reject or override commands.
- Writes are verified by readback, not merely the acknowledgement. On failure check actual state; the command may have reached the device. Readback does not establish physical heater/valve operation. A local lock cannot prevent concurrent changes made via the wired controller or another Modbus client. Avoid competing writers.
- Forced heater overrides and disinfection writes are deliberately removed from the supported control surface pending hardware validation. Existing registry entries for removed entities may need manual cleanup. Do not bypass built-in protection, thermostat, or installer settings.
- CO action can be unknown during possible DHW operation or defrost. Output bits are controller signals rather than proof of physical pump/valve movement.
- Electrical energy is also exposed in kWh (confirmed against one YKF controller); raw counters remain available. Thermal energy remains raw until its unit and reset behavior are verified. Temperature sentinel/encoding behavior and physical data still require verification by firmware/model.
- Polls require registers 0–6, 7–9, 11–12, 100–146, 200–208, 210–211. Unsupported maps are not silently accepted as a supported device. This candidate targets the documented monoblock family, not universal York compatibility.

### Refresh settings

In integration options, set control settings (5–60 s, default 30), operating data (5–120 s, default 15) and configuration (30–600 s, default 300). Timing depends on the gateway. A command checks fresh settings and limits, reads back the written registers and publishes confirmed settings without a full telemetry refresh. T1 is hidden by default; enable its unverified register reading only if useful. Register 132 remains in diagnostics, not as a frequency entity. Existing unique IDs are retained except the obsolete frequency entity; remove it from dashboards manually. Communication counters are included in diagnostics and optional diagnostic entities (disabled by default). A connectivity sensor reports the last successful refresh/recovery. Readback permits up to five reads with bounded delays for slow controllers; no write replay.

### RC3 controls

Settings reads use separate ranges 0–6, 7–9 and 11–12. Register 10 is skipped. Forced operation flags are sampled at the configuration interval. Short polling (default) reuses verified zone targets between checks while the packed mirror, mode and function settings remain consistent. With short polling off or after a mismatch, each settings poll also reads 11–12 separately. Writes use targeted readback.

Overlapping climate temperature calls within 400 ms are combined per circuit. The optional target preview changes the climate temperature attribute immediately, including for automations. Use the confirmed setpoint sensors or the confirmed_temperature attribute in °C for feedback. The pending_temperature attribute clears after completion. Existing options are preserved.

### RC3 communication

The read deadline is adjustable from 1 to 5 seconds (default 2). The same deadline applies separately to establishing a connection. Use 5 s for slow gateways. Write timeout remains 5 s. A transport failure closes the connection before retrying. FC03 busy and gateway exceptions (6, 10, 11) also permit up to three attempts. Invalid data and permanent protocol errors fail immediately.

If a later block fails after a valid setup, only independent readings refreshed this cycle remain available. Control and connectivity stay off until a complete poll succeeds. Diagnostics distinguish logical reads (including readback), FC03 attempts, recovered reads, connection failures and errors by start address. Success percentage includes recovered reads. Counters reset on reload. See [field test and rollback](docs/RC3.md).

### Troubleshooting

FC03 transport failures are retried up to twice (three attempts total), with reconnect and short backoff. Writes are never automatically replayed. A failed telemetry update blocks control until a successful poll. DC bus voltage register 134 is scaled by 10. Climate properties support the HA 2026.11 native temperature API.

Check local connectivity, TCP port, Unit ID, serial parameters and HA logs. If a command is rejected, check controller limits and settings. Report model, firmware, HA and integration versions plus sanitised logs (no credentials or public IP addresses). Use Download diagnostics in Devices & services to capture raw and decoded registers (no gateway address). Follow [the validation checklist](docs/VALIDATION.md).

## Polski

Lokalny monitoring i opcjonalne sterowanie kompatybilnymi pompami York YKF monoblok przez bramkę Modbus TCP–RTU.

### Instalacja

Dodaj `Hub5on/ha-heat-pump-york-ykf` jako niestandardowe repozytorium Integration w HACS, zainstaluj, uruchom ponownie HA i dodaj **York YKF Heat Pump** w Urządzenia i usługi. Ręcznie: skopiuj katalog `custom_components/york_ykf` do custom_components HA.

Podaj host bramki, port TCP (domyślnie 8899) i Unit ID (domyślnie 1; zgodny ze sterownikiem). Bramka musi pracować w trybie Modbus TCP z poprawnymi parametrami RTU. Nie wystawiaj Modbus do internetu.

### Bezpieczeństwo i kompatybilność

- Nowe instalacje domyślnie nie zapisują rejestrów. Aktualizacja zachowuje dotychczasowe opcje. Porównaj temperatury, tryb, flagi i limity z panelem fizycznym. Dopiero potem włącz sterowanie w opcjach integracji.
- Sterowanie CWU, w tym zmiana temperatury, wymaga osobnego potwierdzenia mapowania BIT2 rejestru 0. Zmień CWU na panelu fizycznym i obserwuj flagi zasilania; upewnij się, że nie zmienia się inna strefa. Bez potwierdzenia przełącznik CWU jest niedostępny, a tryb climate nieznany.
- Nastawy są weryfikowane według bieżących limitów urządzenia (201–208). Nastawa CO w Auto albo przy aktywnej krzywej jest blokowana. Zmień tryb osobno przed zmianą temperatury. Jeśli dotychczasowa nastawa jest niezgodna z nowym trybem, zmień tryb na panelu fizycznym.
- Zmiana trybu i zezwolenia CO wykorzystuje jedną operację FC16. Jeśli sterownik jej nie obsługuje, użyj panelu fizycznego; nie ma automatycznego zapisu zastępczego ani cofania.
- Każdy zapis wymaga odczytu kontrolnego. Błąd nie oznacza, że urządzenie na pewno nie otrzymało komendy. Sprawdź stan na panelu. Blokada w HA nie zapobiega równoczesnej zmianie przez panel lub innego klienta Modbus.
- Wymuszenia grzałek i zapis dezynfekcji są wyłączone do czasu testów sprzętowych. Stare encje mogą wymagać usunięcia z rejestru HA. Nie omijaj zabezpieczeń urządzenia.
- Akcja CO może być nieznana podczas możliwego grzania CWU lub odszraniania. Wyjścia sterownika nie są potwierdzeniem fizycznej pracy pompy lub zaworu.
- Energia elektryczna jest również dostępna w kWh (potwierdzona na jednym sterowniku YKF); surowe liczniki pozostają dostępne. Energia cieplna pozostaje surowa do potwierdzenia jednostki i resetów. Kodowanie temperatur i wartości zastępcze należy potwierdzić na danym firmware.
- Odczyt wymaga rejestrów 0–6, 7–9, 11–12, 100–146, 200–208 i 210–211. Wersja RC dotyczy udokumentowanej rodziny monoblok, a nie wszystkich modeli York.

### Odświeżanie

W opcjach integracji ustaw odczyt nastaw (5–60 s, domyślnie 30), parametrów pracy (5–120 s, domyślnie 15) oraz konfiguracji (30–600 s, domyślnie 300). Czas zależy od bramki. Po zapisie odczytywane są zapisane rejestry, a potwierdzony stan publikowany bez oczekiwania na telemetrię. T1 domyślnie ukryty; opcja pozwala wyświetlić niezweryfikowany odczyt. Rejestr 132 pozostaje w diagnostyce, bez encji częstotliwości. Dotychczasowe unique_id zachowane poza usuniętą częstotliwością; usuń stare wskazanie z kart ręcznie. Statystyki komunikacji dostępne w diagnostyce i opcjonalnych encjach diagnostycznych (domyślnie wyłączonych). Sensor połączenia pokazuje stan ostatniego odczytu/odzyskiwania. Odczyt potwierdzający może wykonać do pięciu prób z przerwami; bez ponawiania zapisu.

### Sterowanie w RC3

Odczyt nastaw jest podzielony na zakresy 0–6, 7–9 i 11–12. Rejestr 10 jest pomijany. Wymuszenia są odczytywane z częstotliwością konfiguracji. Krótki odczyt (domyślny) wykorzystuje sprawdzone nastawy stref pomiędzy kontrolami, jeśli zgadzają się z rejestrem 2, a tryb i funkcje się nie zmieniły. Po wykryciu rozbieżności lub wyłączeniu skrótu każdy odczyt nastaw obejmuje dodatkowe osobne zapytanie o 11–12.

Integracja łączy nakładające się zmiany temperatury climate w oknie 400 ms osobno dla CO i CWU. Opcjonalny podgląd od razu zmienia atrybut temperatury również dla automatyzacji. Do potwierdzenia używaj sensorów nastaw lub atrybutu confirmed_temperature w °C. Atrybut pending_temperature znika po zakończeniu operacji (wartość null). Zapisane opcje zostają zachowane.

### Komunikacja w RC3

Limit odczytu można ustawić od 1 do 5 s (domyślnie 2 s). Taki sam limit obowiązuje osobno przy nawiązywaniu połączenia. Dla wolnych bramek wybierz 5 s. Limit zapisu pozostaje równy 5 s. Po błędzie transmisji integracja zamyka połączenie przed ponowieniem. Wyjątki FC03 o kodach 6, 10 i 11 również dopuszczają do trzech prób. Nieprawidłowe dane i trwałe błędy protokołu kończą odczyt od razu.

Jeśli po poprawnym uruchomieniu zawiedzie kolejny blok, dostępne pozostają niezależne pomiary odświeżone w tym cyklu. Sterowanie jest zablokowane do pełnego odczytu. Diagnostyka rozróżnia odczyty logiczne, próby FC03, odzyskane odczyty, błędy połączenia i adresy bloków z błędami. Skuteczność uwzględnia odczyty odzyskane. Liczniki zerują się po przeładowaniu. Zobacz [plan testu i powrotu do RC2](docs/RC3.md).

### Problemy

Odczyt FC03 przy błędzie transmisji jest ponawiany maksymalnie dwukrotnie (trzy próby łącznie), z ponownym połączeniem i przerwą. Zapis nigdy nie jest automatycznie powtarzany. Nieudany odczyt blokuje sterowanie do czasu odzyskania komunikacji. Napięcie szyny DC z rejestru 134 jest mnożone przez 10. Encje climate obsługują nowe API temperatur HA 2026.11.

Sprawdź połączenie, port, Unit ID, parametry RTU i logi HA. Przy odrzuconym zapisie zweryfikuj ustawienia i limity sterownika. Zgłaszając błąd podaj model, firmware, wersję HA i integracji oraz zanonimizowane logi. Pobierz diagnostykę integracji w Urządzenia i usługi, aby zapisać rejestry surowe i zdekodowane (bez adresu bramki). Skorzystaj z [listy testów](docs/VALIDATION.md).

MIT license.
