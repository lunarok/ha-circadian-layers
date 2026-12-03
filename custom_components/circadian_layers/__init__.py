"""Circadian Layers: circadian, lumen-aware lighting per room for Home Assistant.

The Home Assistant glue (config flow, coordinator, platforms) is not written yet.
The lighting logic lives in the ``engine`` package, which is pure Python and
does not import Home Assistant, so it can be unit tested on its own.
"""

DOMAIN = "circadian_layers"
