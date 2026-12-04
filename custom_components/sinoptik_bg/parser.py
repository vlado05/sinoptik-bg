"""HTML parser for Sinoptik.bg pages."""
from __future__ import annotations

import re
from bs4 import BeautifulSoup

CONDITION_MAP = {
    "гръмотевична буря": "lightning-rainy",
    "дъжд с гръмотевици": "lightning-rainy",
    "буря": "lightning-rainy",
    "предимно слънчево": "sunny",
    "слънчево": "sunny",
    "предимно ясно": "clear-night",
    "ясно": "clear-night",
    "променлива облачност": "partlycloudy",
    "променл. облачност": "partlycloudy",
    "частична облачност": "partlycloudy",
    "предимно облачно": "cloudy",
    "значителна облачност": "cloudy",
    "облачно": "cloudy",
    "мъгла": "fog",
    "слаб дъжд": "rainy",
    "дъжд": "rainy",
    "превалявания": "rainy",
    "слаб сняг": "snowy",
    "сняг": "snowy",
}


def condition_to_ha(value, hour=None):
    """Map Bulgarian description to a Home Assistant weather condition."""
    raw = (value or "").strip().lower()
    for phrase, condition in sorted(CONDITION_MAP.items(), key=lambda item: -len(item[0])):
        if phrase in raw:
            if condition == "clear-night":
                return "sunny" if hour is not None and 6 <= hour < 20 else "clear-night"
            return condition
    if "ясно" in raw:
        return "sunny" if hour is not None and 6 <= hour < 20 else "clear-night"
    if "снеж" in raw:
        return "snowy"
    if "бур" in raw or "гръмот" in raw:
        return "lightning-rainy"
    if "дъжд" in raw or "валеж" in raw:
        return "rainy"
    if "облач" in raw:
        return "cloudy"
    if "слън" in raw:
        return "sunny"
    if "мъг" in raw:
        return "fog"
    return "cloudy"


def number(value):
    """Extract first numeric value from text."""
    if value is None:
        return None
    match = re.search(r"-?\d+(?:[,.]\d+)?", str(value).replace("\u2212", "-"))
    return float(match.group().replace(",", ".")) if match else None


def text(node):
    return node.get_text(" ", strip=True) if node else ""


def _first_text(node, selectors):
    """Return text from the first matching selector."""
    for selector in selectors:
        found = node.select_one(selector)
        if found:
            value = text(found)
            if value:
                return value
    return ""


def _first_number(node, selectors):
    """Return the first numeric value from a list of possible selectors."""
    for selector in selectors:
        found = node.select_one(selector)
        if found:
            value = number(text(found))
            if value is not None:
                return value
    return None


def _parse_labelled_current_values(soup, data):
    """Read current values from labelled information rows."""
    for wrapper in soup.select(".wfCurrentWrapper, .wfCurrentInfoItem, .wfCurrentDetailsItem"):
        heading = _first_text(wrapper, [".wfCurrentHeading", ".wfCurrentTitle", ".wfCurrentName", "strong", "b"]).lower()
        value = _first_text(wrapper, [".wfCurrentValue", ".wfCurrentData", ".wfCurrentText", "span"])
        parsed = number(value)
        if not heading or parsed is None:
            continue
        if "наляган" in heading:
            data["pressure"] = parsed
        elif "влажност" in heading:
            data["humidity"] = parsed
        elif "uv" in heading:
            data["uv_index"] = parsed
        elif "облачност" in heading:
            data["cloudiness"] = parsed
        elif "вероятност за валеж" in heading:
            data["precipitation_probability"] = parsed
        elif "количество валеж" in heading:
            data["precipitation"] = parsed
        elif "видимост" in heading:
            data["visibility"] = parsed


def parse_current(soup: BeautifulSoup):
    """Parse current weather conditions."""
    condition_raw = _first_text(soup, [
        ".wfCurrentWindContainer strong", ".wfCurrentCond",
        ".wfCurrentCondition", ".wfCurrentDescription",
    ])
    if not condition_raw:
        icon = soup.select_one(".wfCurrentImg, .wfCurrentIcon img, .wfCurrentWeather img")
        if icon:
            condition_raw = icon.get("alt") or icon.get("title") or ""

    data = {
        "temperature": _first_number(soup, [".wfCurrentTemp", ".wfCurrentTemperature", ".wfCurrentDegree"]),
        "condition_raw": condition_raw,
        "feels_like": _first_number(soup, [".wfCurrentFeelTemp span", ".wfCurrentFeelTemp", ".wfCurrentFeelsLike"]),
        "wind_speed": _first_number(soup, [".wfCurrentWind", ".wfCurrentWindSpeed"]),
    }
    _parse_labelled_current_values(soup, data)
    data["condition"] = condition_to_ha(data["condition_raw"])
    return {key: value for key, value in data.items() if value is not None and value != ""}


def parse_hourly(soup: BeautifulSoup):
    """Parse one record per full hour and retain available weather details."""
    result = []
    seen = set()
    for item in soup.select("#wfTabHourlyContentSlide .wfByHour, .wfByHour"):
        datetime_text = _first_text(item, [".wfByHourHour", ".wfByHourTime", "time"])
        hour_match = re.search(r"(?<!\d)(\d{1,2}):(\d{2})(?!\d)", datetime_text)
        if not hour_match:
            continue
        hour, minute = int(hour_match.group(1)), int(hour_match.group(2))
        if minute != 0 or hour in seen:
            continue

        raw = _first_text(item, [".wfByHourCond", ".wfByHourCondition", ".wfByHourDescription"])
        if not raw:
            icon = item.select_one("img")
            raw = (icon.get("alt") or icon.get("title") or "") if icon else ""
        temperature = _first_number(item, [".wfByHourTemp", ".wfByHourTemperature"])
        if temperature is None:
            continue

        row = {
            "datetime": datetime_text,
            "temperature": temperature,
            "condition": condition_to_ha(raw, hour),
            "condition_raw": raw,
            "wind_speed": _first_number(item, [".wfByHourWind", ".wfByHourWindSpeed"]),
            "feels_like": _first_number(item, [".wfByHourFeelTemp", ".wfByHourFeelsLike", ".wfByHourFeel"]),
            "precipitation_probability": _first_number(item, [".wfByHourRainValue", ".wfByHourRainProbability", ".wfByHourPrecipitationProbability"]),
            "precipitation": _first_number(item, [".wfByHourRainAmount", ".wfByHourPrecipitation", ".wfByHourRainMm"]),
            "pressure": _first_number(item, [".wfByHourPressure"]),
            "humidity": _first_number(item, [".wfByHourHumidity"]),
            "cloudiness": _first_number(item, [".wfByHourCloudiness", ".wfByHourCloudinessValue"]),
        }
        seen.add(hour)
        result.append({key: value for key, value in row.items() if value is not None and value != ""})
    return result


def parse_daily(soup: BeautifulSoup):
    """Parse daily forecast cards."""
    result = []
    for item in soup.select(".wf5dayRight"):
        raw = _first_text(item, [".wf5dayRightCond", ".wf5dayRightCondition"])
        if not raw:
            icon = item.select_one("img")
            raw = (icon.get("alt") or icon.get("title") or "") if icon else ""
        date_text = _first_text(item, [".wf5dayRightDay", ".wf5dayRightDate"])
        temps = re.findall(r"-?\d+(?:[,.]\d+)?", _first_text(item, [".wf5dayRightTemp"]))
        row = {
            "datetime": date_text,
            "condition": condition_to_ha(raw, 12),
            "condition_raw": raw,
            "temperature_low": float(temps[0].replace(",", ".")) if temps else None,
            "temperature": float(temps[1].replace(",", ".")) if len(temps) > 1 else (float(temps[0].replace(",", ".")) if temps else None),
            "wind_speed": _first_number(item, [".wf5dayRightWind"]),
            "precipitation_probability": _first_number(item, [".wf5dayRightRainValue", ".wf5dayRightRain"]),
            "precipitation": _first_number(item, [".wf5dayRightRainAmount"]),
            "cloudiness": _first_number(item, [".wf5dayRightCloudinessValue", ".wf5dayRightCloudiness"]),
            "uv_index": _first_number(item, [".wf5dayRightUvValue", ".wf5dayRightUv"]),
        }
        result.append({key: value for key, value in row.items() if value is not None and value != ""})
    return [row for row in result if row.get("temperature") is not None]
