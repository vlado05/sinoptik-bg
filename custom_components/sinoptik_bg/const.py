"""Constants for Sinoptik BG."""
from datetime import timedelta

DOMAIN = "sinoptik_bg"
PLATFORMS = ["weather"]
CONF_LOCATION = "location"
CONF_SCAN_INTERVAL = "scan_interval"
DEFAULT_SCAN_INTERVAL = 10
DEFAULT_UPDATE_INTERVAL = timedelta(minutes=DEFAULT_SCAN_INTERVAL)
BASE_URL = "https://www.sinoptik.bg"
USER_AGENT = "Home Assistant Sinoptik BG integration"
