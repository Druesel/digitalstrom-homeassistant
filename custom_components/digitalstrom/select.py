"""One selectable scene list for each enabled active group."""

from homeassistant.components.select import SelectEntity
from homeassistant.exceptions import HomeAssistantError

from .const import DOMAIN
from .rooms import RoomEntity, application, describe, group_info, selected_groups

PARALLEL_UPDATES = 1


async def async_setup_entry(hass, entry, async_add_entities):
    rooms = hass.data[DOMAIN][entry.unique_id]["rooms"]
    groups = selected_groups(entry.options)
    async_add_entities(
        RoomSelect(rooms, key) for key in rooms.targets if key[1] in groups
    )


class RoomSelect(RoomEntity, SelectEntity):
    _attr_icon = "mdi:palette"

    def __init__(self, rooms, key):
        self.rooms = rooms
        self.key = key
        zone = rooms.targets[key]
        group = key[1]
        self.app, name = group_info(zone, group)
        super().__init__(
            rooms.entry.runtime_data, zone, f"group{group}_selection", name
        )
        numbers = {
            s.number for s in zone.scenes.values() if s.group == group and s.number < 64
        }
        if group == 1:
            numbers.update({0, 40})
        self.choices = {
            describe(zone, group, n)["stimmung"]: n
            for n in sorted(numbers, key=lambda n: (n != 0, n != 40, n))
        }

    async def async_added_to_hass(self):
        await super().async_added_to_hass()
        self.rooms.listeners[self.key] = self.async_write_ha_state
        self.async_on_remove(lambda: self.rooms.listeners.pop(self.key, None))

    @property
    def available(self):
        return super().available and bool(application(self.zone, self.app))

    @property
    def current_option(self):
        scene = self.rooms.last.get(self.key)
        if scene is not None:
            return describe(self.zone, self.key[1], scene)["stimmung"]
        return None

    @property
    def options(self):
        options = list(self.choices)
        current = self.current_option
        if current and current not in self.choices:
            options.append(current)
        return options

    @property
    def extra_state_attributes(self):
        attrs = {"group_state": application(self.zone, self.app).get("status")}
        if (scene := self.rooms.last.get(self.key)) is not None:
            attrs.update(describe(self.zone, self.key[1], scene))
        return attrs

    async def async_select_option(self, option):
        if option not in self.choices:
            raise HomeAssistantError("Only reachable room scenes can be selected here")
        await self.zone.call_scene(self.choices[option], self.key[1])
        self.rooms.queue(self.key)
