"""Download only device data, excluding connection addresses and entry metadata."""
from .const import DOMAIN


async def async_get_config_entry_diagnostics(hass, config_entry):
    coordinator = hass.data[DOMAIN][config_entry.entry_id]
    data = coordinator.data or {}
    return {
        "last_update_success": coordinator.ready,
        "needs_recovery": coordinator._needs_recovery,
        "fresh_blocks_on_partial_update": data.get("fresh_blocks") if coordinator.last_update_success else [],
        "read_timeout": coordinator.read_timeout,
        "short_poll": coordinator.entry.options.get("short_poll", True),
        "short_disabled_reason": coordinator.short_disabled_reason,
        "preview_target": coordinator.entry.options.get("preview_target", False),
        "controls_enabled": coordinator.controls_enabled,
        "dhw_bit_confirmed": coordinator.dhw_bit_confirmed,
        "poll_intervals": coordinator.intervals,
        "communication": {
            **coordinator.communication,
            "requests_by_block": dict(coordinator.communication["requests_by_block"]),
            "timeouts_by_block": dict(coordinator.communication["timeouts_by_block"]),
            "errors_by_register": dict(coordinator.communication["errors_by_register"]),
            "read_success_percent": coordinator.read_success_percent,
        },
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
