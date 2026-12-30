DOMAIN = "york_ykf"
DEFAULT_PORT = 8899
DEFAULT_SLAVE = 1
DEFAULT_SCAN_INTERVAL = 15
POLL_OPTIONS = {
    "control_interval": (30, 5, 60),
    "telemetry_interval": (15, 5, 120),
    "configuration_interval": (300, 30, 600),
}


def poll_intervals(options):
    result = {}
    for key, (default, low, high) in POLL_OPTIONS.items():
        value = options.get(key, default)
        result[key] = value if type(value) is int and low <= value <= high else default
    return result

CONF_HOST = "host"
CONF_PORT = "port"
CONF_SLAVE = "slave"

# Dokumentacja York YKF: mapa sterownika przewodowego i parametrów urządzenia.
PLC_READ_START = 0
PLC_READ_COUNT = 13
UNIT_READ_START = 100
UNIT_READ_COUNT = 47
