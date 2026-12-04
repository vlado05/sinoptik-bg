"""HTML parser for Sinoptik.bg pages."""
from __future__ import annotations

import re
from bs4 import BeautifulSoup

CONDITION_MAP = {
    "слънчево": "sunny",
    "предимно слънчево": "sunny",
    "ясно": "clear-night",
    "предимно ясно": "clear-night",
    "променлива облачност": "partlycloudy",
    "променл. облачност": "partlycloudy",
    "предимно облачно": "cloudy",
    "частична облачност": "partlycloudy",
    "облачно": "cloudy",
    "значителна облачност": "cloudy",
    "мъгла": "fog",
    "дъжд": "rainy",
    "слаб дъжд": "rainy",
    "превалявания": "rainy",
    "сняг": "snowy",
    "слаб сняг": "snowy",
    "гръмотевична буря": "lightning-rainy",
    "буря": "lightning-rainy",
}


def condition_to_ha(value):
    """Map Bulgarian description to a Home Assistant weather condition."""
    text = (value or "").strip().lower()
    for phrase, condition in sorted(CONDITION_MAP.items(), key=lambda item: -len(item[0])):
        if phrase in text:
            if phrase in ("ясно", "предимно ясно"):
                from datetime import datetime
                return "sunny" if 6 <= datetime.now().hour < 20 else "clear-night"
            return condition
    if "ясно" in text:
        from datetime import datetime
        return "sunny" if 6 <= datetime.now().hour < 20 else "clear-night"
    if "снеж" in text:
        return "snowy"
    if "дъжд" in text or "валеж" in text:
        return "rainy"
    if "бур" in text or "гръмот" in text:
        return "lightning-rainy"
    if "облач" in text:
        return "cloudy"
    if "слън" in text:
        return "sunny"
    if "мъг" in text:
        return "fog"
    return "cloudy"


def number(value):
    """Extract first numeric value from text."""
    if not value:
        return None
    match = re.search(r"-?\d+(?:[,.]\d+)?", str(value))
    return float(match.group().replace(",", ".")) if match else None


def text(node):
    return node.get_text(" ", strip=True) if node else ""


def parse_current(soup: BeautifulSoup):
    """Parse current weather conditions."""
    data = {
        "temperature": number(text(soup.select_one(".wfCurrentTemp"))),
        "condition_raw": text(soup.select_one(".wfCurrentWindContainer strong")),
        "feels_like": number(text(soup.select_one(".wfCurrentFeelTemp span"))),
        "wind_speed": number(text(soup.select_one(".wfCurrentWind"))),
    }
    for wrapper in soup.select(".wfCurrentWrapper"):
        heading = text(wrapper.select_one(".wfCurrentHeading")).lower()
        value = text(wrapper.select_one(".wfCurrentValue"))
        if "наляган" in heading:
            data["pressure"] = number(value)
        elif "влажност" in heading:
            data["humidity"] = number(value)
        elif "uv индекс" in heading:
            data["uv_index"] = number(value)
        elif "облачност" in heading:
            data["cloudiness"] = number(value)
        elif "вероятност за валежи" in heading:
            data["precipitation_probability"] = number(value)
        elif "видимост" in heading:
            data["visibility"] = number(value)
    data["condition"] = condition_to_ha(data["condition_raw"])
    return {key: value for key, value in data.items() if value is not None}


def parse_hourly(soup: BeautifulSoup):
    """Parse hourly forecast cards."""
    result = []
    for item in soup.select("#wfTabHourlyContentSlide .wfByHour"):
        raw = text(item.select_one(".wfByHourCond"))
        result.append({
            "datetime": text(item.select_one(".wfByHourHour")),
            "temperature": number(text(item.select_one(".wfByHourTemp"))),
            "condition": condition_to_ha(raw),
            "condition_raw": raw,
            "wind_speed": number(text(item.select_one(".wfByHourWind"))),
        })
    return [row for row in result if row["temperature"] is not None]


def parse_daily(soup: BeautifulSoup):
    """Parse daily forecast cards."""
    result = []
    for item in soup.select(".wf5dayRight"):
        raw = text(item.select_one(".wf5dayRightCond"))
        temps = re.findall(r"-?\d+(?:[,.]\d+)?", text(item.select_one(".wf5dayRightTemp")))
        result.append({
            "datetime": text(item.select_one(".wf5dayRightDay")),
            "condition": condition_to_ha(raw),
            "condition_raw": raw,
            "temperature_low": float(temps[0].replace(",", ".")) if temps else None,
            "temperature": float(temps[1].replace(",", ".")) if len(temps) > 1 else (float(temps[0].replace(",", ".")) if temps else None),
        })
    return [row for row in result if row["temperature"] is not None]
