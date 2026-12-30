from datetime import datetime

from homeassistant.components.sensor import (
    SensorEntity, SensorDeviceClass, SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity import EntityCategory
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import YorkYKFCoordinator


PLC_SENSORS = {
    "plc_mode_setting", "target_temp", "t1s_zone2", "dhw_setpoint", "room_air_setpoint",
    "plc_power_flags", "function_settings", "climate_curve_zone1", "climate_curve_zone2",
    "forced_water_heating", "forced_tbh", "forced_ibh1",
}
CONFIG_DEPENDENT = {
    "t1b_temp", "room_temp_ta", "dhw_temp_t5", "buffer_temp_tbt1", "buffer_temp_tbt2", "solar_temp",
}

SENSORS = [
    ("plc_mode_setting", "Tryb zadany sterownika (kod)", None, None),
    ("unit_mode", "Tryb rzeczywisty jednostki (kod)", None, None),
    ("target_temp", "Temperatura zadana strefy 1", "°C", "temperature"),
    ("water_in_temp", "Temperatura wody wlot", "°C", "temperature"),
    ("water_out_temp", "Temperatura wody wylot", "°C", "temperature"),
    ("ambient_temp", "Temperatura zewnętrzna", "°C", "temperature"),
    ("compressor_frequency", "Częstotliwość sprężarki", "Hz", "frequency"),
    ("fan_speed", "Prędkość wentylatora", "rpm", None),
    ("pmv_opening", "Otwarcie zaworu PMV", "P", None),
    ("t3_condenser_temp", "Temperatura wymiennika zewnętrznego T3", "°C", "temperature"),
    ("compressor_discharge_temp", "Temperatura tłoczenia sprężarki", "°C", "temperature"),
    ("compressor_return_air_temp", "Temperatura ssania sprężarki", "°C", "temperature"),
    ("t1_water_out_temp", "Temperatura wody T1 (niezweryfikowana)", "°C", "temperature"),
    ("t1b_temp", "Temperatura T1B", "°C", "temperature"),
    ("t2_liquid_temp", "Temperatura czynnika T2", "°C", "temperature"),
    ("t2b_gas_temp", "Temperatura czynnika T2B", "°C", "temperature"),
    ("room_temp_ta", "Temperatura pomieszczenia Ta", "°C", "temperature"),
    ("dhw_temp_t5", "Temperatura zasobnika CWU T5", "°C", "temperature"),
    ("high_pressure", "Ciśnienie wysokie", "kPa", "pressure"),
    ("low_pressure", "Ciśnienie niskie", "kPa", "pressure"),
    ("outdoor_current", "Prąd jednostki zewnętrznej", "A", None),
    ("outdoor_voltage", "Napięcie jednostki zewnętrznej", "V", None),
    ("buffer_temp_tbt1", "Temperatura bufora Tbt1", "°C", "temperature"),
    ("buffer_temp_tbt2", "Temperatura bufora Tbt2", "°C", "temperature"),
    ("compressor_runtime_hours", "Całkowity czas pracy sprężarki", "h", "duration"),
    ("unit_capacity_code", "Kod wydajności urządzenia", None, None),
    ("current_error_code", "Kod aktualnego błędu", None, None),
    ("error_code_1", "Kod błędu 1", None, None),
    ("error_code_2", "Kod błędu 2", None, None),
    ("error_code_3", "Kod błędu 3", None, None),
    ("hydraulic_software_version", "Wersja oprogramowania modułu hydraulicznego", None, None),
    ("wired_controller_version", "Wersja sterownika przewodowego", None, None),
    ("dc_bus_current", "Prąd szyny DC", "A", None),
    ("dc_bus_voltage", "Napięcie szyny DC", "V", None),
    ("tf_module_temp", "Temperatura modułu TF", "°C", "temperature"),
    ("calculated_t1s_zone1", "Obliczona nastawa T1S strefy 1", "°C", "temperature"),
    ("calculated_t1s_zone2", "Obliczona nastawa T1S strefy 2", "°C", "temperature"),
    ("water_flow", "Przepływ wody", "m³/h", None),
    ("outdoor_current_limit_scheme", "Typ ograniczenia częstotliwości", None, None),
    ("hydraulic_module_power", "Moc cieplna pompy ciepła", "kW", "power"),
    ("solar_temp", "Temperatura solarna", "°C", "temperature"),
    ("parallel_units_status", "Status jednostek równoległych", None, None),
    ("electric_energy_kwh", "Energia elektryczna York", "kWh", "energy"),
    ("electric_energy_counter_raw", "Licznik energii elektrycznej (surowy)", None, None),
    ("output_energy_counter_raw", "Licznik energii wyjściowej (surowy)", None, None),
    ("t1s_zone2", "Temperatura zadana strefy 2", "°C", "temperature"),
    ("dhw_setpoint", "Temperatura zadana CWU", "°C", "temperature"),
    ("room_air_setpoint", "Temperatura zadana pomieszczenia", "°C", "temperature"),
    ("plc_power_flags", "Flagi zasilania i stref", None, None),
    ("function_settings", "Ustawienia funkcji sterownika", None, None),
    ("climate_curve_zone1", "Krzywa klimatyczna strefy 1", None, None),
    ("climate_curve_zone2", "Krzywa klimatyczna strefy 2", None, None),
    ("forced_water_heating", "Wymuszenie ogrzewania wody – kod", None, None),
    ("forced_tbh", "Wymuszenie TBH – kod", None, None),
    ("forced_ibh1", "Wymuszenie IBH – kod", None, None),
]


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator: YorkYKFCoordinator = hass.data[DOMAIN][entry.entry_id]
    entities = [
        YorkYKFSensor(coordinator, entry, key, name, unit, kind)
        for key, name, unit, kind in SENSORS
    ]
    entities.extend(
        YorkYKFCommunicationSensor(coordinator, entry, key, name, unit, kind)
        for key, name, unit, kind in (
            ("last_response_ms", "Czas odpowiedzi Modbus", "ms", "duration"),
            ("read_requests", "Liczba odczytów Modbus", None, None),
            ("read_attempts", "Próby wysłania FC03", None, None),
            ("read_success_percent", "Skuteczność odczytów Modbus", "%", None),
            ("mean_response_ms", "Średni czas odpowiedzi Modbus", "ms", "duration"),
            ("max_response_ms", "Maksymalny czas odpowiedzi Modbus", "ms", "duration"),
            ("read_timeouts", "Przekroczenia czasu odczytu Modbus", None, None),
            ("connect_failures", "Nieudane połączenia TCP", None, None),
            ("reconnects", "Ponowne połączenia TCP", None, None),
            ("recovered_reads", "Odzyskane odczyty Modbus", None, None),
            ("last_error_address", "Adres ostatniego błędu odczytu", None, None),
            ("last_error_utc", "Ostatni błąd odczytu Modbus", None, "timestamp"),
            ("last_error_kind", "Przyczyna ostatniego błędu odczytu", None, None),
            ("read_retries", "Ponowione odczyty Modbus", None, None),
            ("read_failures", "Błędy odczytu Modbus", None, None),
            ("command_failures", "Nieudane polecenia Modbus", None, None),
            ("last_success_utc", "Ostatni udany odczyt Modbus", None, "timestamp"),
        )
    )
    async_add_entities(entities)


class YorkYKFSensor(CoordinatorEntity, SensorEntity):
    """Pojedynczy parametr pompy York YKF."""

    def __init__(self, coordinator, entry, key, name, unit, kind):
        super().__init__(coordinator)
        self._key = key
        self._attr_unique_id = f"{entry.entry_id}_{key}"
        self._attr_name = name
        # Preserve existing entity IDs; use a valid rpm unit for new statistics.
        self._attr_native_unit_of_measurement = unit
        self._attr_device_info = {
            "identifiers": {(DOMAIN, entry.entry_id)},
            "name": "York YKF Heat Pump",
            "manufacturer": "York",
            "model": "YKF",
        }
        if key in {"electric_energy_counter_raw", "output_energy_counter_raw", "unit_capacity_code", "parallel_units_status", "plc_power_flags", "function_settings"}:
            self._attr_entity_category = EntityCategory.DIAGNOSTIC
        if kind == "energy":
            self._attr_device_class = SensorDeviceClass.ENERGY
            self._attr_state_class = SensorStateClass.TOTAL_INCREASING
        elif kind == "temperature":
            self._attr_device_class = SensorDeviceClass.TEMPERATURE
            self._attr_state_class = SensorStateClass.MEASUREMENT
        elif kind == "pressure":
            self._attr_device_class = SensorDeviceClass.PRESSURE
            self._attr_state_class = SensorStateClass.MEASUREMENT
        elif kind == "frequency":
            self._attr_state_class = SensorStateClass.MEASUREMENT
        elif kind == "power":
            self._attr_device_class = SensorDeviceClass.POWER
            self._attr_state_class = SensorStateClass.MEASUREMENT
        elif kind == "duration":
            self._attr_state_class = SensorStateClass.TOTAL_INCREASING

    @property
    def available(self):
        if self._key in CONFIG_DEPENDENT:
            return self.coordinator.ready
        return self.coordinator.block_available("plc" if self._key in PLC_SENSORS else "unit")

    @property
    def native_value(self):
        data = self.coordinator.data
        if self._key == "electric_energy_kwh":
            return data.get("electric_energy_counter_raw")
        return data.get(self._key)


class YorkYKFCommunicationSensor(YorkYKFSensor):
    """Session communication diagnostics, not equipment counters."""

    def __init__(self, coordinator, entry, key, name, unit, kind):
        super().__init__(coordinator, entry, "communication_" + key, name, unit, None)
        self._metric = key
        self._attr_entity_category = EntityCategory.DIAGNOSTIC
        self._attr_entity_registry_enabled_default = False
        if kind == "timestamp":
            self._attr_device_class = SensorDeviceClass.TIMESTAMP
        elif kind == "duration":
            self._attr_device_class = SensorDeviceClass.DURATION
            self._attr_state_class = SensorStateClass.MEASUREMENT

    @property
    def available(self):
        return True

    @property
    def native_value(self):
        if self._metric == "read_success_percent":
            return self.coordinator.read_success_percent
        value = self.coordinator.communication.get(self._metric)
        if self._metric.endswith("_utc") and value:
            return datetime.fromisoformat(value)
        return value
