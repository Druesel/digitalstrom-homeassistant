import logging
from datetime import timedelta
from typing import Any, override

import async_timeout
from homeassistant.exceptions import ConfigEntryAuthFailed

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator

from .api.apartment import DigitalstromApartment
from .api.exceptions import InvalidAuth

_LOGGER = logging.getLogger(__name__)

SCAN_INTERVAL = timedelta(seconds=30)

type DigitalstromConfigEntry = ConfigEntry[DigitalstromApartmentStatusCoordinator]


class DigitalstromApartmentStatusCoordinator(DataUpdateCoordinator[None]):
    config_entry: DigitalstromConfigEntry

    def __init__(
        self,
        hass: HomeAssistant,
        entry: DigitalstromConfigEntry,
        apartment: DigitalstromApartment,
    ) -> None:
        super().__init__(
            hass,
            _LOGGER,
            name="Digitalstrom Apartment Status",
            update_interval=SCAN_INTERVAL,
            config_entry=entry,
        )
        self.apartment = apartment
        self.climate = DigitalstromClimateCoordinator(hass, apartment)

    @override
    async def _async_update_data(self) -> None:
        await self.apartment.update_apartment_status()


class DigitalstromClimateCoordinator(DataUpdateCoordinator):
    """Share one dSS temperature status poll across thermostats and follower zones."""

    def __init__(self, hass: HomeAssistant, apartment: DigitalstromApartment):
        """Initialize my coordinator."""
        super().__init__(
            hass,
            _LOGGER,
            name="Digitalstrom Climate",
            update_interval=timedelta(seconds=60),
        )
        self.apartment = apartment

    @override
    async def _async_update_data(self) -> dict[str, Any]:
        try:
            async with async_timeout.timeout(10):
                await self.apartment.get_zone_climate_data()
        except InvalidAuth as err:
            raise ConfigEntryAuthFailed from err
        return {}
