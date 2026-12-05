"""Weather entity for Sinoptik BG."""
from __future__ import annotations

import re
from datetime import datetime, timedelta

from homeassistant.components.weather import WeatherEntity, WeatherEntityFeature
from homeassistant.const import (
    UnitOfLength,
    UnitOfPrecipitationDepth,
    UnitOfPressure,
    UnitOfSpeed,
    UnitOfTemperature,
)
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.util import dt as dt_util

from .const import DOMAIN


class SinoptikWeather(CoordinatorEntity, WeatherEntity):
    """Represent current Sinoptik weather and forecasts."""

    _attr_has_entity_name = False
    _attr_native_temperature_unit = UnitOfTemperature.CELSIUS
    _attr_native_pressure_unit = UnitOfPressure.HPA
    _attr_native_wind_speed_unit = UnitOfSpeed.KILOMETERS_PER_HOUR
    _attr_native_visibility_unit = UnitOfLength.KILOMETERS
    _attr_native_precipitation_unit = UnitOfPrecipitationDepth.MILLIMETERS
    _attr_supported_features = (
        WeatherEntityFeature.FORECAST_HOURLY | WeatherEntityFeature.FORECAST_DAILY
    )

    def __init__(self, coordinator, entry):
        super().__init__(coordinator)
        self._attr_unique_id = entry.entry_id
        self._attr_name = "Sinoptik BG"
        self._attr_attribution = "Данни: Sinoptik.bg"

    @property
    def native_temperature(self):
        return self.coordinator.data.get("current", {}).get("temperature")

    @property
    def condition(self):
        current = self.coordinator.data.get("current", {})
        raw = current.get("condition_raw", "").lower()
        if "ясно" in raw:
            return "sunny" if 6 <= dt_util.now().hour < 20 else "clear-night"
        return current.get("condition")

    @staticmethod
    def _rounded(value):
        """Return a whole-number value while preserving missing data."""
        return round(value) if value is not None else None

    @property
    def native_pressure(self):
        return self._rounded(self.coordinator.data.get("current", {}).get("pressure"))

    @property
    def humidity(self):
        return self._rounded(self.coordinator.data.get("current", {}).get("humidity"))

    @property
    def cloud_coverage(self):
        return self.coordinator.data.get("current", {}).get("cloudiness")

    @property
    def uv_index(self):
        return self.coordinator.data.get("current", {}).get("uv_index")

    @property
    def native_visibility(self):
        return self._rounded(self.coordinator.data.get("current", {}).get("visibility"))

    @property
    def native_wind_speed(self):
        speed = self.coordinator.data.get("current", {}).get("wind_speed")
        return self._rounded(speed * 3.6) if speed is not None else None

    @property
    def native_apparent_temperature(self):
        return self.coordinator.data.get("current", {}).get("feels_like")

    @property
    def extra_state_attributes(self):
        current = self.coordinator.data.get("current", {})
        return {
            "city": self.coordinator.data.get("city"),
            "feels_like": current.get("feels_like"),
            "condition_raw": current.get("condition_raw"),
            "uv_index": current.get("uv_index"),
            "cloudiness": current.get("cloudiness"),
            "precipitation_probability": current.get("precipitation_probability"),
            "precipitation": current.get("precipitation"),
            "visibility": self._rounded(current.get("visibility")),
            "wind_direction": current.get("wind_direction"),
        }

    async def async_forecast_hourly(self):
        now = dt_util.now()
        day = now.date()
        previous = None
        forecasts = []
        for row in self.coordinator.data.get("hourly", []):
            match = re.search(r"(?<!\d)(\d{1,2}:\d{2})(?!\d)", str(row.get("datetime", "")))
            if not match or row.get("temperature") is None:
                continue
            clock = datetime.strptime(match.group(1), "%H:%M").time()
            if previous is not None and clock < previous:
                day += timedelta(days=1)
            previous = clock
            stamp = datetime.combine(day, clock, tzinfo=now.tzinfo)
            forecast = {
                "datetime": dt_util.as_utc(stamp).isoformat(),
                "condition": row.get("condition"),
                "native_temperature": row.get("temperature"),
                "native_wind_speed": self._rounded(row["wind_speed"] * 3.6) if row.get("wind_speed") is not None else None,
                "native_apparent_temperature": row.get("feels_like"),
                "precipitation_probability": row.get("precipitation_probability"),
                "native_precipitation": row.get("precipitation"),
                "native_pressure": self._rounded(row.get("pressure")),
                "humidity": self._rounded(row.get("humidity")),
                "cloud_coverage": row.get("cloudiness"),
            }
            forecasts.append({key: value for key, value in forecast.items() if value is not None})
        return forecasts

    async def async_forecast_daily(self):
        now = dt_util.now()
        months = {
            "януари": 1, "февруари": 2, "март": 3, "април": 4,
            "май": 5, "юни": 6, "юли": 7, "август": 8,
            "септември": 9, "октомври": 10, "ноември": 11, "декември": 12,
        }
        forecasts = []
        for row in self.coordinator.data.get("daily", []):
            match = re.search(r"(\d{1,2})\s+([а-я]+)", str(row.get("datetime", "")).lower())
            if not match or row.get("temperature") is None:
                continue
            month = months.get(match.group(2))
            if month is None:
                continue
            year = now.year + (1 if month < now.month else 0)
            try:
                stamp = datetime(year, month, int(match.group(1)), tzinfo=now.tzinfo)
            except ValueError:
                continue
            forecast = {
                "datetime": stamp.isoformat(),
                "condition": row.get("condition"),
                "native_temperature": row.get("temperature"),
                "native_wind_speed": self._rounded(row["wind_speed"] * 3.6) if row.get("wind_speed") is not None else None,
                "precipitation_probability": row.get("precipitation_probability"),
                "native_precipitation": row.get("precipitation"),
                "cloud_coverage": row.get("cloudiness"),
                "uv_index": row.get("uv_index"),
            }
            if row.get("temperature_low") is not None:
                forecast["native_templow"] = row["temperature_low"]
            forecasts.append({key: value for key, value in forecast.items() if value is not None})
        return forecasts


async def async_setup_entry(hass, entry, async_add_entities):
    """Set up the Sinoptik weather entity."""
    async_add_entities([SinoptikWeather(hass.data[DOMAIN][entry.entry_id], entry)])
