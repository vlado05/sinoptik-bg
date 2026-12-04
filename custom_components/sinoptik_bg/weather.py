"""Weather entity for Sinoptik BG."""
from __future__ import annotations

from datetime import datetime, time
from homeassistant.components.weather import WeatherEntity, WeatherEntityFeature
from homeassistant.const import UnitOfLength, UnitOfPressure, UnitOfSpeed, UnitOfTemperature
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN


class SinoptikWeather(CoordinatorEntity, WeatherEntity):
    """Represent current Sinoptik weather and forecasts."""

    _attr_has_entity_name = True
    _attr_native_temperature_unit = UnitOfTemperature.CELSIUS
    _attr_native_pressure_unit = UnitOfPressure.HPA
    _attr_native_wind_speed_unit = UnitOfSpeed.KILOMETERS_PER_HOUR
    _attr_native_visibility_unit = UnitOfLength.KILOMETERS
    _attr_supported_features = (
        WeatherEntityFeature.FORECAST_HOURLY | WeatherEntityFeature.FORECAST_DAILY
    )

    def __init__(self, coordinator, entry):
        super().__init__(coordinator)
        self._attr_unique_id = entry.entry_id
        self._attr_name = "Времето"
        self._attr_attribution = "Данни: Sinoptik.bg"

    @property
    def native_temperature(self):
        return self.coordinator.data.get("current", {}).get("temperature")

    @property
    def condition(self):
        return self.coordinator.data.get("current", {}).get("condition")

    @property
    def native_pressure(self):
        return self.coordinator.data.get("current", {}).get("pressure")

    @property
    def humidity(self):
        return self.coordinator.data.get("current", {}).get("humidity")

    @property
    def native_wind_speed(self):
        return self.coordinator.data.get("current", {}).get("wind_speed")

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
        }

    async def async_forecast_hourly(self):
        return [_forecast_row(row, hourly=True) for row in self.coordinator.data.get("hourly", [])]

    async def async_forecast_daily(self):
        return [_forecast_row(row, hourly=False) for row in self.coordinator.data.get("daily", [])]


def _forecast_row(row, hourly):
    """Convert parser output to Home Assistant forecast format."""
    raw_date = row.get("datetime", "")
    parsed = None
    for fmt in ("%H:%M", "%d.%m", "%d.%m.%Y"):
        try:
            parsed = datetime.strptime(raw_date, fmt)
            break
        except ValueError:
            continue
    if parsed is None:
        parsed = datetime.now().replace(minute=0, second=0, microsecond=0)
    if hourly and parsed.year == 1900:
        now = datetime.now()
        parsed = parsed.replace(year=now.year, month=now.month, day=now.day)
    result = {
        "datetime": parsed,
        "condition": row.get("condition"),
        "temperature": row.get("temperature"),
    }
    if not hourly and row.get("temperature_low") is not None:
        result["templow"] = row["temperature_low"]
    if row.get("wind_speed") is not None:
        result["wind_speed"] = row["wind_speed"]
    return result


async def async_setup_entry(hass, entry, async_add_entities):
    """Set up the Sinoptik weather entity."""
    async_add_entities([SinoptikWeather(hass.data[DOMAIN][entry.entry_id], entry)])
