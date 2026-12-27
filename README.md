# Heliograph for Home Assistant

Shows the solar inverters behind a [Heliograph](https://github.com/Timdebruijn/heliograph) bridge
in Home Assistant, without an MQTT broker. It reads the bridge's local REST API every 15 seconds.

This integration only reads. It cannot change a setting of the bridge or an inverter, and it does
not need the admin password.

**Use either this integration or the bridge's MQTT output for Home Assistant.** With both, every
inverter appears twice.

## Installation

Requires Home Assistant 2026.10 or newer. Tested with Heliograph firmware 0.41.

1. Add `https://github.com/Timdebruijn/ha-heliograph` as a custom repository of type *Integration*,
   download Heliograph and restart Home Assistant. Do this in **Settings > Marketplace**, or in HACS
   on Home Assistant 2026.10. To install by hand instead, copy `custom_components/heliograph` to the
   `custom_components` folder of your configuration.
2. Go to **Settings > Devices & services > Add integration** and choose **Heliograph**.
3. Enter the IP address or hostname of the bridge.

If the address changes later, choose **Reconfigure** in the menu of the integration.

## What you get

- One device per inverter, with a sensor for each measurement it reports. Names are in English or
  Dutch, following the language of Home Assistant.
- *Inverter online*, which is normally off at night. The measurements are then unavailable, not 0.

## Development

```bash
uv venv --python 3.14 .venv
uv pip install --python .venv/bin/python -r requirements-dev.txt
# Again with Home Assistant's own pins: the test helpers break on newer transitive versions.
uv pip install --python .venv/bin/python -r requirements-dev.txt \
  -c .venv/lib/python3.14/site-packages/homeassistant/package_constraints.txt
.venv/bin/pytest
.venv/bin/ruff check . && .venv/bin/ruff format --check .
```
