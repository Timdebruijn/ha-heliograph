"""Constants for the Heliograph integration."""

from datetime import timedelta

DOMAIN = "heliograph"
SCAN_INTERVAL = timedelta(seconds=15)

# The REST API publishes flags as 0/1 numbers without saying that they are flags.
FLAG_MEASUREMENTS = frozenset(
    {
        "control.active_power_limit_enabled",
        "grid.connected",
        "inverter.error_words_changed",
        "inverter.fault",
    }
)
