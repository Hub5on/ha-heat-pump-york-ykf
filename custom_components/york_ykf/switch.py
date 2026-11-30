"""Przełączniki sterujące celowo nie są udostępniane.

Rejestr 0 zawiera niezależne bity dla strefy 1, strefy 2 i CWU.
Bez potwierdzenia konfiguracji instalacji oraz testu kierunku zapisu
nie wystawiamy ogólnego przełącznika ON/OFF, który mógłby zmienić
nie tę funkcję, której oczekuje użytkownik.
"""

async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([])
