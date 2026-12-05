"""Sensors for Sinoptik BG."""
from __future__ import annotations

from homeassistant.components.sensor import SensorEntity
from homeassistant.const import PERCENTAGE
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN


class SinoptikPrecipitationProbabilitySensor(CoordinatorEntity, SensorEntity):
    """Current probability of precipitation from Sinoptik."""

    _attr_has_entity_name = True
    _attr_name = "Вероятност за валежи"
    _attr_icon = "mdi:weather-rainy"
    _attr_native_unit_of_measurement = PERCENTAGE
    _attr_state_class = "measurement"

    def __init__(self, coordinator, entry):
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.entry_id}_precipitation_probability"
        self._attr_device_info = {
            "identifiers": {(DOMAIN, entry.entry_id)},
            "name": "Sinoptik BG",
            "manufacturer": "Sinoptik.bg",
        }

    @property
    def native_value(self):
        return self.coordinator.data.get("current", {}).get("precipitation_probability")


async def async_setup_entry(hass, entry, async_add_entities):
    """Set up Sinoptik sensors."""
    coordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([SinoptikPrecipitationProbabilitySensor(coordinator, entry)])
