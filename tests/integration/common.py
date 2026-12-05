"""Entity ids and helpers shared by the tests that drive a configured room."""

from homeassistant.core import HomeAssistant

MOTION = "binary_sensor.motion"
LUX = "sensor.lux"
ROOM_ID = "room_living"

AUTOMATION = "switch.living_room_circadian_layers_automation"
DETECTOR = "switch.living_room_circadian_layers_detector_motion"
PRESENCE = "binary_sensor.living_room_circadian_layers_presence"
DECISION = "sensor.living_room_circadian_layers_decision"
SCENE = "select.living_room_circadian_layers_scene"
REQUESTED = "sensor.living_room_circadian_layers_requested_lumens"
MISSING = "sensor.living_room_circadian_layers_missing_lumens"
TARGET = "sensor.living_room_circadian_layers_target_illuminance"
PHASE = "sensor.circadian_layers_circadian_phase"
SLEEP = "switch.circadian_layers_sleep_mode"
AWAY = "switch.circadian_layers_pause_while_away"
CEILING = "light.ceiling"
FLOOR = "light.floor"


async def set_state(hass: HomeAssistant, entity_id: str, state: str, **attributes) -> None:
    hass.states.async_set(entity_id, state, attributes)
    await hass.async_block_till_done()


async def call(hass: HomeAssistant, domain: str, service: str, entity_id: str, **data) -> None:
    await hass.services.async_call(domain, service, {"entity_id": entity_id, **data}, blocking=True)
    await hass.async_block_till_done()


ADOPT = "switch.living_room_circadian_layers_adopt_external_switching"
MOTION_LIGHTING = "switch.living_room_circadian_layers_motion_lighting"
CIRCADIAN = "switch.living_room_circadian_layers_circadian_tracking"


async def update_lamp(hass: HomeAssistant, entry, light: str, **changes) -> None:
    """Change a lamp's settings in its room."""
    for subentry in entry.subentries.values():
        lamps = dict(subentry.data.get("lamps") or {})
        if light in lamps:
            lamps[light] = {**lamps[light], **changes}
            hass.config_entries.async_update_subentry(
                entry, subentry, data={**subentry.data, "lamps": lamps}
            )
            await hass.async_block_till_done()
            return
    raise KeyError(light)
