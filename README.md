# York YKF Heat Pump

[Polski](#polski) · [English](#english) · [Changelog](CHANGELOG.md)

## Polski

Integracja łączy Home Assistant z pompą ciepła York YKF typu monoblok przez lokalną bramkę Modbus TCP–RTU. Pokazuje m.in. temperatury wody, przepływ, moc cieplną i częstotliwość pracy sprężarki. Możesz też sterować ogrzewaniem (CO) i ciepłą wodą użytkową (CWU).

### Instalacja

1. W HACS dodaj [to repozytorium](https://github.com/Hub5on/ha-heat-pump-york-ykf) jako niestandardowe repozytorium typu **Integracja** i pobierz **York YKF Heat Pump**. Przy instalacji ręcznej skopiuj katalog `custom_components/york_ykf` do `/config/custom_components/`.
2. Uruchom ponownie Home Assistant. Wybierz **Ustawienia → Urządzenia i usługi → Dodaj integrację → York YKF Heat Pump**.
3. Podaj adres bramki, port TCP (domyślnie `8899`) i adres sterownika (Unit ID, domyślnie `1`).

W bramce włącz konwersję Modbus TCP na RTU. Parametry portu szeregowego muszą odpowiadać ustawieniom sterownika. Nie udostępniaj portu Modbus w internecie.

### Sterowanie

Nowa instalacja działa w trybie odczytu. Aktualizacja zachowuje Twoje ustawienia.

1. Porównaj temperatury, tryb pracy i limity z panelem pompy. Jeśli się zgadzają, w opcjach integracji włącz **Zezwól na zapis Modbus**.
2. Aby sterować CWU, włącz i wyłącz CWU na panelu pompy. Sprawdź, czy w rejestrze 0 zmienia się bit 2 (wartość 4), a stan CO pozostaje bez zmian. Dopiero wtedy zaznacz potwierdzenie w opcjach.
3. Temperaturę zmienisz na termostacie CO lub CWU w Home Assistant. W trybie Auto lub przy aktywnej krzywej grzewczej nie można ręcznie ustawić temperatury wody CO. Tryb i temperaturę zmieniaj osobno.

**Podgląd temperatury** pokazuje nową nastawę od razu, również w automatyzacjach. Jeśli automatyzacja ma czekać na potwierdzenie pompy, użyj czujnika nastawy lub atrybutu `confirmed_temperature` (°C). Atrybut `pending_temperature` zawiera wartość oczekującą na zapis i wraca do `null` po zakończeniu operacji.

Integracja łączy szybkie zmiany temperatury w ciągu 400 ms osobno dla CO i CWU. Po zapisie odczytuje zmienione rejestry. Jeśli pojawi się błąd, sprawdź stan na panelu przed kolejną próbą. Polecenie mogło dotrzeć do pompy mimo braku odpowiedzi.

### Odczyty i diagnostyka

| Ustawienie | Domyślnie | Zakres |
|---|---:|---:|
| Parametry pracy | 15 s | 5–120 s |
| Nastawy | 30 s | 5–60 s |
| Konfiguracja i limity | 300 s | 30–600 s |
| Limit czasu odczytu | 2 s | 1–5 s |

Zostaw włączony **Krótki odczyt nastaw**, jeśli wartości na panelu i w Home Assistant są zgodne. Po wyłączeniu tej opcji integracja sprawdza rejestry 11–12 przy każdym odczycie nastaw. W obu trybach pomija rejestr 10.

Gdy część odczytów się nie powiedzie, sterowanie pozostaje zablokowane do następnego pełnego odczytu. W diagnostyce sprawdź liczbę ponowień i przekroczeń czasu dla poszczególnych bloków. Liczniki zerują się po przeładowaniu integracji.

### Ograniczenia

- Sterownik musi obsługiwać zakresy 0–6, 7–9, 11–12, 100–146, 200–208 i 210–211. Zmiana trybu CO wymaga FC16. Jeśli sterownik odrzuca polecenie, zmień tryb na panelu. Unikaj równoczesnych zapisów z kilku urządzeń.
- Podczas odszraniania lub grzania CWU stan pracy CO może być nieznany. Sygnał wyjścia zaworu lub pompy nie potwierdza fizycznego ruchu urządzenia.
- Jednostkę licznika energii elektrycznej (kWh) sprawdzono na jednym sterowniku. Licznik energii cieplnej pozostaje surowy. Odczyt T1 jest domyślnie ukryty. Integracja nie pozwala wymuszać pracy grzałek ani uruchamiać dezynfekcji.

Przy [zgłoszeniu problemu](https://github.com/Hub5on/ha-heat-pump-york-ykf/issues) podaj model pompy, wersję sterownika, Home Assistanta i integracji. Dołącz diagnostykę po usunięciu danych prywatnych. [Opis rejestrów i testów](docs/VALIDATION.md).

## English

Connect a York YKF monobloc heat pump to Home Assistant through a local Modbus TCP-to-RTU gateway. The integration reports water temperatures, flow, heat output and compressor frequency. It also supports space heating and domestic hot water (DHW) control.

### Installation

1. Add [this repository](https://github.com/Hub5on/ha-heat-pump-york-ykf) to HACS as a custom **Integration** repository and download **York YKF Heat Pump**. For manual installation, copy the `custom_components/york_ykf` folder into `/config/custom_components/`.
2. Restart Home Assistant. Go to **Settings → Devices & services → Add integration → York YKF Heat Pump**.
3. Enter the gateway address, TCP port (default `8899`) and controller Unit ID (default `1`).

Enable Modbus TCP-to-RTU conversion on the gateway and match its serial settings to the controller. Keep the Modbus port off the public internet.

### Control

New installations start in read-only mode. Updates keep your settings.

1. Compare temperatures, operating mode and limits with the wired controller. If they match, select **Enable Modbus writes** in the integration options.
2. To enable DHW control, switch DHW on and off at the wired controller. Confirm that bit 2 of register 0 (value 4) changes while space heating stays unchanged. Only then tick the DHW confirmation in the options.
3. Use the heating or DHW thermostat in Home Assistant to change the target. Auto mode and active weather compensation block manual heating water targets. Change the mode and temperature separately.

**Target preview** immediately updates the thermostat target, including the value seen by automations. For confirmed values, use the setpoint sensor or the `confirmed_temperature` attribute (°C). The `pending_temperature` attribute holds the requested value until the operation finishes, then returns to `null`.

The integration groups temperature changes within 400 ms separately for heating and DHW. It reads back the affected registers after each write. If a command fails, check the wired controller before trying again. The pump may have received the command even if the reply was lost.

### Polling and diagnostics

| Setting | Default | Range |
|---|---:|---:|
| Operating data | 15 s | 5–120 s |
| Setpoints | 30 s | 5–60 s |
| Configuration and limits | 300 s | 30–600 s |
| Read timeout | 2 s | 1–5 s |

Leave **Short settings reads** enabled if the Home Assistant values match the controller. Turning it off checks registers 11–12 on every settings poll. Both modes skip register 10.

After a partial refresh, control stays disabled until a full read succeeds. Diagnostics show retries and timeouts by register block. Reloading the integration resets the counters.

### Limitations

- The controller must support registers 0–6, 7–9, 11–12, 100–146, 200–208 and 210–211. Heating mode changes require FC16. If the controller rejects a mode change, use the wired panel. Avoid simultaneous writes from multiple devices.
- The heating action may be unknown during defrost or DHW heating. Controller outputs alone cannot confirm physical pump or valve movement.
- The electrical energy unit (kWh) was verified on one controller. The heat energy counter is raw. T1 is hidden by default. Forced heater operation and disinfection commands are unavailable.

When [reporting an issue](https://github.com/Hub5on/ha-heat-pump-york-ykf/issues), include the model, controller firmware, Home Assistant and integration versions. Remove private data from diagnostics before sharing. [Register map and tests](docs/VALIDATION.md).

[MIT License](LICENSE)
