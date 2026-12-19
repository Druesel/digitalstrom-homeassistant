"""dSS room state, independent of physical push buttons."""

from __future__ import annotations

import asyncio
import logging
import re
from time import monotonic

from homeassistant.core import callback
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)
# Group identifiers are independent of the scene numbers.
GROUPS = {
    1: ("lights", "Licht"),
    2: ("shades", "Schatten"),
    3: ("heating", "Heizung"),
    4: ("audio", "Audio"),
    5: ("video", "Video"),
    9: ("cooling", "Kühlung"),
    10: ("ventilation", "Raumlüftung"),
    11: ("windows", "Fenster"),
    12: ("recirculation", "Umluft"),
    13: ("awnings", "Schatten (Markise)"),
}
PRESETS = {
    0: 0,
    5: 1,
    17: 2,
    18: 3,
    19: 4,
    32: 10,
    33: 11,
    20: 12,
    21: 13,
    22: 14,
    34: 20,
    35: 21,
    23: 22,
    24: 23,
    25: 24,
    36: 30,
    37: 31,
    26: 32,
    27: 33,
    28: 34,
    38: 40,
    39: 41,
    29: 42,
    30: 43,
    31: 44,
}
SPECIAL = {
    0: "Aus",
    40: "Langsam Aus",
    64: "Auto Standby",
    65: "Panik",
    67: "Standby",
    68: "Deep Off",
    69: "Schlafen",
    70: "Aufwachen",
    71: "Anwesend",
    72: "Abwesend",
    73: "Klingel",
    74: "Alarm 1",
    75: "Zone Aktiv",
    76: "Feuer",
    83: "Alarm 2",
    84: "Alarm 3",
    85: "Alarm 4",
    86: "Wind",
    88: "Regen",
    90: "Hagel",
    92: "Luftverschmutzung",
    93: "Einbruch",
}
for index in range(4):
    SPECIAL[index + 1] = f"Bereich {index + 1} Aus"
    SPECIAL[index + 6] = f"Bereich {index + 1} Ein"


CONF_EXCLUDED_SCENE_TYPES = "excluded_scene_types"
DEFAULT_EXCLUDED_SCENE_TYPES = ("audio", "video")
SCENE_TYPES = {key: title for group, (key, title) in GROUPS.items() if group != 13}


def selected_groups(options):
    """Treat both dSS awning representations as shading."""
    excluded = options.get(CONF_EXCLUDED_SCENE_TYPES, DEFAULT_EXCLUDED_SCENE_TYPES)
    return {
        group
        for group, (key, _) in GROUPS.items()
        if ("shades" if group == 13 else key) not in excluded
    }


def retired_room_entity(dsuid, unique_id, groups):
    """Match only the redundant room entities introduced in 1.1.0."""
    match = re.fullmatch(
        re.escape(dsuid)
        + r"_zone[0-9]+_(?:measurement_(?:temperature|humidity|brightness)"
        r"|motion|group(?P<group>[0-9]+)_selection)",
        unique_id,
    )
    if not match:
        return None
    if match["group"] is None:
        return True
    group = int(match["group"])
    return group not in groups if group in GROUPS else None


def application(zone, key):
    return next(
        (a for a in zone.status.get("applications", []) if a.get("id") == key), {}
    )


def active_groups(zone):
    for group in GROUPS:
        if group in zone.group_ids and application(zone, GROUPS[group][0]):
            yield group
    # Some dSS installations expose awnings under shade group 2.
    if (
        2 in zone.group_ids
        and application(zone, "awnings")
        and not application(zone, "shades")
        and 13 not in zone.group_ids
    ):
        yield 2


def group_info(zone, group):
    if group == 2 and application(zone, "awnings") and not application(zone, "shades"):
        return "awnings", "Schatten"
    return GROUPS[group]


def describe(zone, group, scene):
    named = zone.scenes.get(f"{group}_{scene}")
    name = (named.name if named else None) or ""
    number = PRESETS.get(scene)
    title = SPECIAL.get(scene)
    if title is None:
        title = f"Stimmung {number}" if number is not None else f"Szene {scene}"
    if name and name != title:
        title = f"{title} - {name}"
    return dict(
        zone_id=zone.zone_id,
        group_id=group,
        scene_id=scene,
        nummer=number,
        bezeichnung=name,
        stimmung=title,
    )


class RoomEntity(CoordinatorEntity):
    _attr_has_entity_name = True

    def __init__(self, coordinator, zone, suffix, name):
        super().__init__(coordinator)
        self.zone = zone
        uid = f"{zone.apartment.dsuid}_zone{zone.zone_id}"
        self._attr_unique_id = f"{uid}_{suffix}"
        self._attr_name = name
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, uid)},
            name=zone.name,
            manufacturer="digitalSTROM",
            model="Zone",
            suggested_area=zone.name,
            via_device=(DOMAIN, zone.apartment.dsuid),
        )

    @property
    def available(self):
        return super().available and bool(self.zone.status)


class RoomScenes:
    """Serialize reconciliation. A read never creates a scene call event."""

    def __init__(self, hass, entry):
        self.hass = hass
        self.entry = entry
        self.apartment = entry.runtime_data.apartment
        self.targets = {
            (z.zone_id, g): z
            for z in self.apartment.zones.values()
            if 0 < z.zone_id < 65534
            for g in active_groups(z)
        }
        self.last = {}
        self.listeners = {}
        self.pending = {}
        self.generation = dict.fromkeys(self.targets, 0)
        self.recent = {}
        self.task = None
        self.closed = False
        self.fingerprints = {}
        self.apartment.client.register_event_callback(self.event)
        entry.async_on_unload(self.close)
        entry.async_on_unload(
            entry.runtime_data.async_add_listener(self.status_changed)
        )
        self.status_changed()

    @callback
    def close(self):
        self.closed = True
        self.apartment.client.unregister_event_callback(self.event)
        if self.task:
            self.task.cancel()

    @callback
    def status_changed(self):
        if not self.entry.runtime_data.last_update_success:
            return
        for key, z in self.targets.items():
            zid, g = key
            app = application(z, group_info(z, g)[0])
            fingerprint = (
                app.get("status"),
                tuple(
                    (s.get("id"), s.get("status"))
                    for s in z.status.get("scenarios", [])
                    if s.get("id", "").startswith(f"applicationZone-z{zid}-g{g}-")
                ),
            )
            if self.fingerprints.get(key) != fingerprint or key not in self.last:
                self.queue(key)
            self.fingerprints[key] = fingerprint

    def queue(self, key):
        if self.closed or key not in self.targets:
            return
        self.pending[key] = None
        if not self.task or self.task.done():
            self.task = self.entry.async_create_background_task(
                self.hass, self.refresh(), "digitalSTROM room states"
            )

    def publish(self, key, scene):
        self.last[key] = scene
        if listener := self.listeners.get(key):
            listener()

    async def refresh(self):
        while self.pending:
            key = next(iter(self.pending))
            del self.pending[key]
            version = self.generation[key]
            zid, g = key
            try:
                async with asyncio.timeout(6):
                    data = await self.apartment.client.request(
                        f"zone/getLastCalledScene?id={zid}&groupID={g}"
                    )
                scene = int(data["scene"])
            except Exception as err:
                _LOGGER.debug(
                    "Last scene unavailable for %s (%s)", key, type(err).__name__
                )
                if version == self.generation[key]:
                    self.last.pop(key, None)
                    if listener := self.listeners.get(key):
                        listener()
            else:
                if version == self.generation[key]:
                    self.publish(key, scene)
            await asyncio.sleep(0.1)

    async def event(self, data):
        kind = data.get("name")
        if kind not in (
            "callScene",
            "callSceneBus",
            "undoScene",
            "undoSceneBus",
            "streamConnected",
        ):
            return
        src = data.get("source") or {}
        props = data.get("properties") or {}
        if src.get("isDevice") in (True, "true", "1"):
            return
        try:
            zid = int(src.get("zoneID", props.get("zoneID", 0)) or 0)
            group = int(src.get("groupID", props.get("groupID", 0)) or 0)
            scene = int(props.get("sceneID", -1))
        except (ValueError, TypeError):
            return
        key = (zid, group)
        if kind.startswith("call") and key in self.targets and scene >= 0:
            previous = self.recent.get(key)
            now = monotonic()
            # Pair one bus notification with its matching local echo only.
            if (
                previous
                and previous[0] == scene
                and previous[1] != kind
                and now - previous[2] < 0.8
            ):
                self.recent.pop(key, None)
                return
            self.recent[key] = (scene, kind, now)
            self.generation[key] += 1
            self.publish(key, scene)
            self.hass.bus.async_fire(
                "digitalstrom_scene_called",
                {
                    **describe(self.targets[key], group, scene),
                    "config_entry_id": self.entry.entry_id,
                    "zone_name": self.targets[key].name,
                },
            )
            return
        # A broadcast/undo can leave different last scenes in each group.
        for target in self.targets:
            if (not zid or target[0] == zid) and (not group or target[1] == group):
                self.generation[target] += 1
                self.queue(target)
