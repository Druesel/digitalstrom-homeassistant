"""Lightweight regression tests (Python 3.12+, aiohttp). No network or hardware."""

import asyncio
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, Mock

pkg = types.ModuleType("ds")
pkg.__path__ = [
    str(Path(__file__).resolve().parents[1] / "custom_components" / "digitalstrom")
]
sys.modules["ds"] = pkg
for path, attrs in {
    "homeassistant.exceptions": {"HomeAssistantError": Exception},
    "homeassistant.helpers.update_coordinator": {
        "CoordinatorEntity": type(
            "CoordinatorEntity",
            (),
            {"__init__": lambda self, c: setattr(self, "coordinator", c)},
        )
    },
    "homeassistant.helpers.device_registry": {"DeviceInfo": dict},
    "homeassistant.core": {"callback": lambda f: f},
    "homeassistant.components.button": {"ButtonEntity": type("ButtonEntity", (), {})},
    "homeassistant.components.select": {"SelectEntity": type("SelectEntity", (), {})},
}.items():
    sys.modules[path] = types.SimpleNamespace(**attrs)

from ds.api.apartment import DigitalstromApartment
from ds.api.client import DigitalstromClient
from ds.api.exceptions import InvalidAuth
from ds.api.zone import DigitalstromZone
from ds.rooms import RoomScenes, describe
from ds.select import RoomSelect


class Tests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.client = DigitalstromClient("localhost", 8080, False)
        self.client.request = AsyncMock(return_value={"scene": 0})
        self.apt = DigitalstromApartment(self.client, "demo")
        self.z = DigitalstromZone(self.client, self.apt, 5)
        self.apt.zones[5] = self.z
        self.z.group_ids = [1, 2, 48]
        self.z.status = {"applications": [{"id": "lights", "status": "off"}]}
        self.z.scenes = {"1_5": types.SimpleNamespace(number=5, group=1, name="Hell")}
        self.hass = Mock()
        entry = Mock()
        entry.runtime_data.apartment = self.apt
        entry.async_create_background_task = lambda hass, coro, name: (
            asyncio.create_task(coro)
        )
        self.rooms = RoomScenes(self.hass, entry)
        self.addCleanup(self.rooms.close)
        await self.rooms.task

    async def test_awning_is_shade(self):
        from ds.rooms import active_groups, group_info

        self.z.status = {"applications": [{"id": "awnings", "status": "closed"}]}
        self.assertEqual(list(active_groups(self.z)), [2])
        self.assertEqual(group_info(self.z, 2), ("awnings", "Schatten"))

    def test_retired_entities(self):
        from ds.rooms import retired_room_entity, selected_groups

        def retired(uid):
            return retired_room_entity("demo", uid, selected_groups({}))

        for suffix in (
            "motion",
            "measurement_temperature",
            "measurement_brightness",
            "measurement_humidity",
            "group4_selection",
            "group5_selection",
        ):
            self.assertTrue(retired("demo_zone5_" + suffix))
        for suffix in (
            "group1_selection",
            "group2_selection",
            "group13_selection",
            "group10_selection",
            "lights_on",
            "climate",
            "control_value",
            "command_69",
        ):
            self.assertFalse(retired("demo_zone5_" + suffix))
        self.assertFalse(retired("other_zone5_motion"))
        self.assertFalse(retired("demo_S1"))

    async def test_room_commands(self):
        from ds.button import RoomCommand, COMMANDS

        self.assertEqual(set(COMMANDS), {64, 67, 68, 69, 70})
        for scene in COMMANDS:
            button = RoomCommand(self.rooms, self.z, scene)
            await button.async_press()
            self.client.request.assert_awaited_with(
                f"zone/callScene?id=5&sceneNumber={scene}"
            )
            await self.rooms.task

    def test_reversible_filter(self):
        from ds.rooms import retired_room_entity, selected_groups, GROUPS, SCENE_TYPES

        audio = "demo_zone5_group4_selection"
        groups = selected_groups({"excluded_scene_types": []})
        self.assertEqual(groups, set(GROUPS))
        self.assertIs(retired_room_entity("demo", audio, groups), False)
        self.assertIsNone(retired_room_entity("demo", "demo_zone5_climate", groups))
        self.assertTrue(retired_room_entity("demo", audio, selected_groups({})))
        self.assertFalse(selected_groups({"excluded_scene_types": list(SCENE_TYPES)}))
        self.assertEqual(
            groups - selected_groups({"excluded_scene_types": ["shades"]}), {2, 13}
        )

    async def test_only_light_and_shade(self):
        from ds.select import async_setup_entry
        from ds.const import DOMAIN

        self.rooms.entry.options = {
            "excluded_scene_types": ["audio", "video", "ventilation"]
        }
        self.rooms.targets.update({(5, g): self.z for g in (2, 4, 5, 10, 13)})
        self.hass.data = {DOMAIN: {self.rooms.entry.unique_id: {"rooms": self.rooms}}}
        entities = []
        await async_setup_entry(self.hass, self.rooms.entry, entities.extend)
        self.assertEqual([e.key[1] for e in entities], [1, 2, 13])

    async def test_default_filter(self):
        from ds.select import async_setup_entry
        from ds.const import DOMAIN

        self.rooms.entry.options = {}
        self.rooms.targets.update({(5, g): self.z for g in (2, 4, 5, 10)})
        self.hass.data = {DOMAIN: {self.rooms.entry.unique_id: {"rooms": self.rooms}}}
        entities = []
        await async_setup_entry(self.hass, self.rooms.entry, entities.extend)
        self.assertEqual([e.key[1] for e in entities], [1, 2, 10])

    async def test_select(self):
        self.assertEqual(list(self.rooms.targets), [(5, 1)])
        sel = RoomSelect(self.rooms, (5, 1))
        self.assertEqual(sel.current_option, "Aus")
        self.assertEqual(sel.options, ["Aus", "Langsam Aus", "Stimmung 1 - Hell"])
        self.assertEqual(describe(self.z, 1, 31)["nummer"], 44)
        self.assertEqual(describe(self.z, 1, 31)["bezeichnung"], "")
        self.z.call_scene = AsyncMock()
        await sel.async_select_option("Stimmung 1 - Hell")
        self.z.call_scene.assert_awaited_once_with(5, 1)
        self.rooms.publish((5, 1), 69)
        self.assertEqual(sel.current_option, "Schlafen")
        with self.assertRaises(Exception):
            await sel.async_select_option("Schlafen")
        self.hass.bus.async_fire.assert_not_called()

    async def test_repeated_calls_and_echo(self):
        for kind in ("callSceneBus", "callScene", "callScene", "callScene"):
            await self.rooms.event(
                {
                    "name": kind,
                    "source": {"zoneID": "5", "groupID": 1},
                    "properties": {"sceneID": "5"},
                }
            )
        self.assertEqual(self.hass.bus.async_fire.call_count, 3)
        self.assertEqual(self.hass.bus.async_fire.call_args.args[1]["nummer"], 1)
        await self.rooms.event(
            {"name": "undoScene", "source": {"zoneID": 5, "groupID": 1}}
        )
        await self.rooms.task
        self.assertEqual(self.rooms.last[(5, 1)], 0)

    async def test_follower_zone(self):
        for value in (31, 0, None):
            zone = {"id": 5, "ControlMode": 2}
            if value is not None:
                zone["ControlValue"] = value
            self.client.request.return_value = {"zones": [zone]}
            await self.apt.get_zone_climate_data()
            self.assertEqual(self.z.climate_control_mode, 2)
            self.assertEqual(self.z.control_value, value)
            self.assertIsNone(self.z.target_temperature)
        self.z.control_value = 31
        self.client.request.return_value = {"zones": []}
        await self.apt.get_zone_climate_data()
        self.assertIsNone(self.z.control_value)

    async def test_heating_and_bridge(self):
        self.client.request_new = AsyncMock(
            return_value={
                "data": {
                    "type": "apartmentStatus",
                    "included": {
                        "zones": [
                            {
                                "id": "5",
                                "attributes": {
                                    "applications": [
                                        {"id": "temperature", "controlValue": 0}
                                    ]
                                },
                            }
                        ]
                    },
                }
            }
        )
        await self.apt.update_apartment_status()
        self.assertEqual(self.z.status["applications"][0]["controlValue"], 0)
        self.apt.excluded_meters = {"bridge"}
        self.client.request.return_value = {
            "result": [{"dSUID": "01", "meterDSUID": "bridge"}]
        }
        self.assertEqual(await self.apt.get_devices(), {})

    async def test_session(self):
        client = DigitalstromClient("localhost", 8080, False)
        client.request_session_token = AsyncMock(side_effect=["first", "second"])
        client._request_raw = AsyncMock(side_effect=[InvalidAuth(), {"ok": True}])
        self.assertTrue((await client.request("read"))["ok"])
        self.assertEqual(client.request_session_token.await_count, 2)
        client._request_raw = AsyncMock(side_effect=TimeoutError)
        with self.assertRaises(TimeoutError):
            await client.request("command")
        client._request_raw.assert_awaited_once()


if __name__ == "__main__":
    unittest.main()
