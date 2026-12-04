"""Fetch and coordinate Sinoptik weather data."""
from __future__ import annotations

import asyncio
import logging
from datetime import timedelta
from urllib.parse import urljoin

from aiohttp import ClientError
from bs4 import BeautifulSoup
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .const import BASE_URL, USER_AGENT, DOMAIN
from .parser import parse_current, parse_hourly, parse_daily

_LOGGER = logging.getLogger(__name__)


class SinoptikCoordinator(DataUpdateCoordinator):
    """Fetch current conditions and forecasts from Sinoptik.bg."""

    def __init__(self, hass, location: str, update_interval: timedelta):
        self.location = location
        self.session = async_get_clientsession(hass)
        self.base = f"{BASE_URL}/{location}"
        super().__init__(
            hass,
            _LOGGER,
            name=f"Sinoptik BG {location}",
            update_interval=update_interval,
        )

    async def _fetch(self, url: str) -> str:
        async with self.session.get(
            url, headers={"User-Agent": USER_AGENT}, timeout=20
        ) as response:
            response.raise_for_status()
            return await response.text()

    async def _async_update_data(self):
        try:
            current_html, hourly_html, daily_html = await asyncio.gather(
                self._fetch(self.base),
                self._fetch(urljoin(self.base + "/", "hourly")),
                self._fetch(urljoin(self.base + "/", "5-days")),
            )
            current_soup = BeautifulSoup(current_html, "html.parser")
            hourly_soup = BeautifulSoup(hourly_html, "html.parser")
            daily_soup = BeautifulSoup(daily_html, "html.parser")
            city = current_soup.select_one("h1.currentCity")
            current = parse_current(current_soup)
            hourly = parse_hourly(hourly_soup)
            daily = parse_daily(daily_soup)
            if current.get("temperature") is None:
                raise UpdateFailed(
                    "Sinoptik current temperature was not found; the page layout may have changed"
                )
            if not hourly:
                _LOGGER.warning("Sinoptik hourly forecast was empty for %s", self.location)
            if not daily:
                _LOGGER.warning("Sinoptik daily forecast was empty for %s", self.location)
            return {
                "city": city.get_text(" ", strip=True) if city else self.location,
                "current": current,
                "hourly": hourly,
                "daily": daily,
            }
        except (ClientError, TimeoutError, ValueError) as err:
            raise UpdateFailed(f"Could not retrieve Sinoptik data: {err}") from err
