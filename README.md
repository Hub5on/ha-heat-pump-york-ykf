# York YKF Heat Pump for Home Assistant

[English](#english) | [Polski](#polski)

Custom integration for monitoring and controlling compatible York YKF air-to-water heat pumps through the controller's Modbus TCP interface.

## English

### Features

- Live telemetry from the heat-pump and hydraulic controller.
- CO climate entity for heating circuit / zone 1.
- DHW climate entity with tank-temperature display and DHW target-temperature control.
- Switches for supported controller functions and heating-zone permissions.
- Select entities for heating curves, quiet-mode level and forced-heating options.
- Local polling; no cloud account or external service is required.

### Requirements

- Home Assistant with custom integrations enabled.
- A York YKF heat pump and its compatible wired controller.
- A Modbus TCP gateway connected to the controller's Modbus interface (for example, a compatible USR gateway).
- Network connectivity from Home Assistant to the gateway.

### Installation using HACS

1. Open **HACS → Integrations**.
2. Open the three-dot menu and select **Custom repositories**.
3. Add `Hub5on/ha-heat-pump-york-ykf` as an **Integration**.
4. Install **York YKF Heat Pump**.
5. Restart Home Assistant.
6. Go to **Settings → Devices & services → Add integration** and search for **York YKF Heat Pump**.

### Manual installation

1. Copy the `custom_components/york_ykf` directory into the `custom_components` directory of your Home Assistant configuration.
2. Restart Home Assistant.
3. Add **York YKF Heat Pump** from **Settings → Devices & services**.

### Configuration

The integration setup asks for:

| Field | Description | Default |
|---|---|---:|
| Host | IP address of the Modbus TCP gateway | — |
| Port | Modbus TCP port configured on the gateway | 8899 |
| Slave / Unit ID | Modbus slave address used by the controller | 1 |

The gateway must be configured for Modbus TCP and the correct serial settings for the heat-pump controller. The port and Unit ID must match the gateway/controller configuration.

### Entities

The integration creates entities for the available data and controls, including:

- **Climate – CO:** operating mode and target water temperature for heating zone 1.
- **Climate – DHW:** DHW tank temperature and target temperature. The target can be changed from Home Assistant.
- **Sensors:** water inlet/outlet temperatures, outdoor temperature, compressor frequency, fan speed, refrigerant pressures and temperatures, water flow, buffer and DHW temperatures, controller values and error codes.
- **Binary sensors:** defrost, protection states, requests, pumps, valves and heater outputs.
- **Switches:** supported zone permissions and controller functions.
- **Numbers:** DHW setpoint and other exposed temperature settings.
- **Selects:** heating curves, quiet-mode level and forced-heating options.

The exact entities available depend on the controller, connected sensors and firmware. Some inputs may report placeholder values if the corresponding physical sensor is not installed.

### Important control notes

- The integration communicates with controller registers. Incorrect register mappings or writes can affect heating operation.
- The DHW climate entity currently exposes DHW temperature setpoint control. Switching DHW on/off from its climate mode selector is intentionally blocked until the controller's BIT2 mapping is verified for different installations. Do not rely on that selector to enable or disable DHW.
- The DHW tank temperature is read from sensor T5. A meaningful reading requires a correctly connected T5 sensor.
- Forced-heating selections are overrides; they are not a substitute for the normal DHW enable setting.

### Troubleshooting

- Verify that Home Assistant can reach the gateway IP address.
- Check the gateway's Modbus TCP port, serial settings and Unit ID.
- Check the Home Assistant logs for `york_ykf` errors.
- Confirm that the controller is powered and its Modbus interface is enabled.
- If a temperature looks implausible, check whether the corresponding physical sensor is connected.

### Support and contributions

Please open an issue and include your Home Assistant version, integration version, controller model, gateway configuration (hide credentials and public IPs), and relevant log messages.

---

## Polski

### Funkcje

- Bieżący odczyt parametrów pompy ciepła i sterownika hydraulicznego.
- Encja klimatyzacji CO dla obiegu grzewczego / strefy 1.
- Encja klimatyzacji CWU z odczytem temperatury zasobnika i możliwością zmiany temperatury zadanej.
- Przełączniki obsługiwanych funkcji sterownika i zezwoleń dla obiegów.
- Encje wyboru krzywych grzewczych, poziomu trybu cichego i wymuszeń grzania.
- Komunikacja lokalna — bez konta w chmurze i usług zewnętrznych.

### Wymagania

- Home Assistant z obsługą integracji niestandardowych.
- Pompa ciepła York YKF z kompatybilnym sterownikiem przewodowym.
- Bramka Modbus TCP podłączona do interfejsu Modbus sterownika (np. kompatybilna bramka USR).
- Łączność sieciowa pomiędzy Home Assistant a bramką.

### Instalacja przez HACS

1. Otwórz **HACS → Integracje**.
2. Otwórz menu z trzema kropkami i wybierz **Repozytoria niestandardowe**.
3. Dodaj `Hub5on/ha-heat-pump-york-ykf` jako **Integration**.
4. Zainstaluj **York YKF Heat Pump**.
5. Uruchom ponownie Home Assistant.
6. Przejdź do **Ustawienia → Urządzenia i usługi → Dodaj integrację** i wyszukaj **York YKF Heat Pump**.

### Instalacja ręczna

1. Skopiuj katalog `custom_components/york_ykf` do katalogu `custom_components` w konfiguracji Home Assistant.
2. Uruchom ponownie Home Assistant.
3. Dodaj **York YKF Heat Pump** w **Ustawienia → Urządzenia i usługi**.

### Konfiguracja

Podczas dodawania integracji podaj:

| Pole | Opis | Domyślnie |
|---|---|---:|
| Host | Adres IP bramki Modbus TCP | — |
| Port | Port Modbus TCP ustawiony w bramce | 8899 |
| Slave / Unit ID | Adres urządzenia Modbus sterownika | 1 |

Bramka musi pracować jako Modbus TCP i mieć poprawnie ustawione parametry portu szeregowego po stronie połączenia ze sterownikiem pompy. Port TCP oraz Unit ID muszą odpowiadać konfiguracji bramki i sterownika.

### Udostępniane encje

Integracja tworzy encje dla dostępnych pomiarów i funkcji, między innymi:

- **Climate – CO:** tryb pracy i temperatura zadana wody dla strefy grzewczej 1.
- **Climate – CWU:** temperatura zasobnika CWU i temperatura zadana. Temperaturę zadaną można zmieniać z Home Assistant.
- **Czujniki:** temperatury wody na wejściu i wyjściu, temperatura zewnętrzna, częstotliwość sprężarki, prędkość wentylatora, ciśnienia i temperatury czynnika, przepływ wody, temperatury bufora i CWU, parametry sterownika oraz kody błędów.
- **Czujniki binarne:** odszranianie, zabezpieczenia, żądania, pompy, zawory i wyjścia grzałek.
- **Przełączniki:** obsługiwane zezwolenia obiegów i funkcje sterownika.
- **Encje Number:** nastawa CWU i pozostałe udostępnione nastawy temperatur.
- **Encje Select:** krzywe grzewcze, poziom trybu cichego i opcje wymuszeń grzania.

Dostępne encje zależą od sterownika, podłączonych czujników i wersji oprogramowania. Niektóre wejścia mogą zwracać wartości zastępcze, jeśli odpowiedni czujnik fizyczny nie jest zainstalowany.

### Ważne informacje dotyczące sterowania

- Integracja komunikuje się bezpośrednio z rejestrami sterownika. Nieprawidłowe mapowanie lub zapis rejestrów może wpłynąć na pracę ogrzewania.
- Encja CWU udostępnia obecnie odczyt temperatury zasobnika i zmianę temperatury zadanej. Zmiana trybu CWU przez selektor trybu encji climate jest celowo zablokowana do czasu potwierdzenia mapowania BIT2 dla różnych instalacji. Nie należy używać tego selektora do włączania ani wyłączania CWU.
- Temperatura zasobnika jest odczytywana z czujnika T5. Poprawny pomiar wymaga podłączenia tego czujnika.
- Opcje wymuszenia grzania są nadpisaniem pracy sterownika, a nie zamiennikiem standardowego zezwolenia na CWU.

### Rozwiązywanie problemów

- Sprawdź, czy Home Assistant ma dostęp do adresu IP bramki.
- Zweryfikuj port Modbus TCP, parametry transmisji szeregowej i Unit ID w bramce.
- Sprawdź logi Home Assistant pod kątem błędów `york_ykf`.
- Upewnij się, że sterownik jest zasilany, a interfejs Modbus jest aktywny.
- Jeśli odczyt temperatury jest nieprawidłowy, sprawdź podłączenie odpowiedniego czujnika.

### Zgłaszanie błędów i rozwój

Zgłaszając problem, podaj wersję Home Assistant, wersję integracji, model sterownika, konfigurację bramki (bez haseł i publicznych adresów IP) oraz odpowiednie wpisy z logów.

## License

MIT
