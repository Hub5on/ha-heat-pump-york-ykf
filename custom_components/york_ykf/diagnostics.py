"""Download only device data, excluding connection addresses and entry metadata."""
from .const import DOMAIN


async def async_get_config_entry_diagnostics(hass, config_entry):
    coordinator = hass.data[DOMAIN][config_entry.entry_id]
    data = coordinator.data or {}
    return {
        "last_update_success": coordinator.last_update_success,
        "controls_enabled": coordinator.controls_enabled,
        "dhw_bit_confirmed": coordinator.dhw_bit_confirmed,
        "poll_intervals": coordinator.intervals,
        "communication": dict(coordinator.communication),
        "registers": {
            "0_12": data.get("raw_plc_registers"),
            "100_146": data.get("raw_unit_registers"),
            "200_208": data.get("raw_limit_registers"),
            "210_211": [data.get("config_210"), data.get("config_211")],
        },
        "decoded": {
            key: value for key, value in data.items() if not key.startswith("raw_")
        },
    }
