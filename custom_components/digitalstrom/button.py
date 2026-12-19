"""Room-wide commands, scoped to a single dSS zone."""

from homeassistant.components.button import ButtonEntity

from .const import DOMAIN
from .rooms import SPECIAL, RoomEntity

PARALLEL_UPDATES = 1

COMMANDS = {
    69: "mdi:sleep",
    70: "mdi:weather-sunset-up",
    67: "mdi:power-standby",
    64: "mdi:timer-outline",
    68: "mdi:power",
}


async def async_setup_entry(hass, entry, async_add_entities):
    rooms = hass.data[DOMAIN][entry.unique_id]["rooms"]
    async_add_entities(
        RoomCommand(rooms, zone, scene)
        for zone in rooms.apartment.zones.values()
        if 0 < zone.zone_id < 65534 and zone.status and zone.group_ids
        for scene in COMMANDS
    )


class RoomCommand(RoomEntity, ButtonEntity):
    def __init__(self, rooms, zone, scene):
        super().__init__(
            rooms.entry.runtime_data, zone, f"command_{scene}", SPECIAL[scene]
        )
        self.rooms = rooms
        self.scene = scene
        self._attr_icon = COMMANDS[scene]

    async def async_press(self):
        await self.zone.call_scene(self.scene)
        for key in self.rooms.targets:
            if key[0] == self.zone.zone_id:
                self.rooms.queue(key)
