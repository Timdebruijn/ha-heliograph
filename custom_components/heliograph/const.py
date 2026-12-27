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

# The measurement ids of firmware 0.41, each with a name in translations/. An id that is not
# listed here keeps the English name that the bridge gives it.
NAMED_MEASUREMENTS = FLAG_MEASUREMENTS | {
    "ac.frequency",
    "ac.phase_l1.current",
    "ac.phase_l1.power",
    "ac.phase_l1.voltage",
    "ac.phase_l2.current",
    "ac.phase_l2.power",
    "ac.phase_l2.voltage",
    "ac.phase_l3.current",
    "ac.phase_l3.power",
    "ac.phase_l3.voltage",
    "ac.power.total",
    "battery.charge_power",
    "battery.current",
    "battery.discharge_power",
    "battery.energy_charged",
    "battery.energy_discharged",
    "battery.port_1.current",
    "battery.port_1.power",
    "battery.port_1.soc",
    "battery.port_1.temperature",
    "battery.port_1.voltage",
    "battery.port_2.current",
    "battery.port_2.power",
    "battery.port_2.soc",
    "battery.port_2.temperature",
    "battery.port_2.voltage",
    "battery.power",
    "battery.soc",
    "battery.temperature",
    "battery.voltage",
    "control.active_power_limit",
    "dc.mppt_1.current",
    "dc.mppt_1.power",
    "dc.mppt_1.voltage",
    "dc.mppt_2.current",
    "dc.mppt_2.power",
    "dc.mppt_2.voltage",
    "dc.mppt_3.current",
    "dc.mppt_3.power",
    "dc.mppt_3.voltage",
    "dc.mppt_4.current",
    "dc.mppt_4.power",
    "dc.mppt_4.voltage",
    "dc.mppt_5.current",
    "dc.mppt_5.power",
    "dc.mppt_5.voltage",
    "dc.power.total",
    "energy.today",
    "energy.total",
    "grid.export_power",
    "grid.import_power",
    "grid.power",
    "inverter.operating_hours",
    "inverter.temperature",
    "load.power",
}
