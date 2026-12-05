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
    """Read current values from labelled rows and their parallel value list."""
    wrappers = soup.select(".wfCurrentWrapper, .wfCurrentInfoItem, .wfCurrentDetailsItem")
    separate_values = soup.select(".wfNonCurrentValue")

    for index, wrapper in enumerate(wrappers):
        heading = _first_text(wrapper, [".wfCurrentHeading", ".wfCurrentTitle", ".wfCurrentName", "strong", "b"]).lower()
        value = _first_text(wrapper, [".wfCurrentValue", ".wfCurrentData", ".wfCurrentText"])
        # Some Sinoptik pages render the labels and values in separate,
        # parallel lists. In that layout the current-value spans are empty.
        if not value and index < len(separate_values):
            value = text(separate_values[index])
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
        elif "вероятност за буря" in heading:
            data["storm_probability"] = parsed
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

    wind_node = soup.select_one(".wfCurrentWindContainer .wfCurrentWind")
    wind_title = wind_node.get("title", "") if wind_node else ""
    wind_direction = wind_title.split(",", 1)[0].strip() or None

    data = {
        "temperature": _first_number(soup, [".wfCurrentTemp", ".wfCurrentTemperature", ".wfCurrentDegree"]),
        "condition_raw": condition_raw,
        "feels_like": _first_number(soup, [".wfCurrentFeelTemp span", ".wfCurrentFeelTemp", ".wfCurrentFeelsLike"]),
        "wind_speed": _first_number(soup, [".wfCurrentWind", ".wfCurrentWindSpeed"]),
        "wind_direction": wind_direction,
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
    """Parse daily forecast cards, tolerating Sinoptik markup variations."""
    result = []

    # Parse the individual day links first. The /5-days page can contain
    # a broad wrapper matching legacy selectors; parsing that wrapper as one
    # forecast row can prevent the per-day fallback from running.
    linked_days = []
    weekday_pattern = (
        r"(?:Понеделник|Вторник|Сряда|Четвъртък|Петък|Събота|Неделя)"
        r"\s+\d{1,2}\s+[а-яА-Я]+"
    )
    seen_link_dates = set()
    for link in soup.find_all("a"):
        row_text = text(link)
        date_match = re.search(weekday_pattern, row_text, re.IGNORECASE)
        if not date_match:
            continue
        temp_matches = re.findall(
            r"([−-]?\s*\d+(?:[,.]\d+)?)\s*°",
            row_text.replace("\u2212", "-")
        )
        if len(temp_matches) < 2:
            continue
        values = [number(value.replace(" ", "")) for value in temp_matches[:2]]
        if any(value is None for value in values):
            continue
        date_text = date_match.group(0)
        if date_text in seen_link_dates:
            continue
        seen_link_dates.add(date_text)

        raw = ""
        icon = link.find("img")
        if icon:
            raw = icon.get("alt") or icon.get("title") or ""
        if not raw:
            lowered = row_text.lower()
            for phrase in sorted(CONDITION_MAP, key=len, reverse=True):
                if phrase in lowered:
                    raw = phrase
                    break

        wind_match = re.search(r"(\d+(?:[,.]\d+)?)\s*m/s", row_text, re.I)
        mm_match = re.search(r"(\d+(?:[,.]\d+)?)\s*mm", row_text, re.I)
        percentages = [
            number(value) for value in re.findall(r"(\d+(?:[,.]\d+)?)\s*%", row_text)
        ]
        percentages = [value for value in percentages if value is not None]
        uv_match = re.search(
            r"(\d+)\s*[-–]\s*(?:нисък|умерен|висок|много висок)",
            row_text, re.I
        )
        linked_days.append({
            "datetime": date_text,
            "condition": condition_to_ha(raw, 12),
            "condition_raw": raw,
            "temperature_low": values[0],
            "temperature": values[1],
            "wind_speed": number(wind_match.group(1)) if wind_match else None,
            "precipitation_probability": percentages[0] if percentages else None,
            "precipitation": number(mm_match.group(1)) if mm_match else None,
            "cloudiness": percentages[2] if len(percentages) >= 3 else (percentages[1] if len(percentages) >= 2 else None),
            "uv_index": number(uv_match.group(1)) if uv_match else None,
        })
    if linked_days:
        return [
            {key: value for key, value in row.items() if value is not None and value != ""}
            for row in linked_days
        ]
    items = soup.select(
        ".wf5dayRight, .wf5dayRightContent, "
        "a[href*='/5-days/'], a[href*='/5days/']"
    )
    seen = set()

    for item in items:
        # Prefer the legacy named fields, but also accept renamed wf5day fields.
        def field_text(*selectors):
            value = _first_text(item, list(selectors))
            if value:
                return value
            for node in item.find_all(True):
                classes = " ".join(node.get("class", []))
                if any(token.lower() in classes.lower() for token in selectors):
                    value = text(node)
                    if value:
                        return value
            return ""

        date_text = field_text(
            ".wf5dayRightDay", ".wf5dayRightDate",
            "wf5dayDay", "wf5dayDate", "Day", "Date"
        )
        temp_text = field_text(
            ".wf5dayRightTemp", "wf5dayTemp", "Temperature"
        )
        raw = field_text(
            ".wf5dayRightCond", ".wf5dayRightCondition",
            "wf5dayCond", "wf5dayCondition", "Condition"
        )
        if not raw:
            icon = item.select_one("img")
            raw = (icon.get("alt") or icon.get("title") or "") if icon else ""

        # Generic fallback for cards whose class names have changed.
        all_text = text(item)
        if not date_text:
            date_match = re.search(
                r"(Понеделник|Вторник|Сряда|Четвъртък|Петък|Събота|Неделя)"
                r"\s+\d{1,2}\s+[а-яА-Я]+(?:\s+\d{4})?",
                all_text, re.IGNORECASE
            )
            date_text = date_match.group(0) if date_match else ""

        temp_source = temp_text or all_text
        temps = re.findall(
            r"(?<!\d)[−-]?\s*\d+(?:[,.]\d+)?\s*°",
            temp_source.replace("\u2212", "-")
        )
        temp_values = [
            number(value.replace("°", "").replace(" ", ""))
            for value in temps
        ]
        temp_values = [value for value in temp_values if value is not None]

        if not temp_values:
            continue

        # Do not duplicate a card when it matches more than one selector.
        key = date_text or f"{temp_values[0]}:{temp_values[-1]}:{raw}"
        if key in seen:
            continue
        seen.add(key)

        def field_number(*selectors):
            value = _first_number(item, list(selectors))
            if value is not None:
                return value
            tokens = [selector.lstrip(".").lower() for selector in selectors]
            for node in item.find_all(True):
                classes = " ".join(node.get("class", [])).lower()
                if any(token in classes for token in tokens):
                    value = number(text(node))
                    if value is not None:
                        return value
            return None

        wind = field_number(".wf5dayRightWind", "wf5dayWind", "Wind")
        rain_probability = field_number(
            ".wf5dayRightRainValue", ".wf5dayRightRain",
            "wf5dayRainValue", "RainValue"
        )
        precipitation = field_number(
            ".wf5dayRightRainAmount", "wf5dayRainAmount", "RainAmount"
        )
        cloudiness = field_number(
            ".wf5dayRightCloudinessValue", ".wf5dayRightCloudiness",
            "wf5dayCloudinessValue", "CloudinessValue"
        )
        uv_index = field_number(
            ".wf5dayRightUvValue", ".wf5dayRightUv",
            "wf5dayUvValue", "UvValue"
        )

        # Extract common measurements from the card's text if class selectors
        # are unavailable in the current Sinoptik page version.
        if wind is None:
            match = re.search(r"(\d+(?:[,.]\d+)?)\s*m/s", all_text, re.I)
            wind = number(match.group(1)) if match else None
        percentages = [
            number(value) for value in re.findall(r"(\d+(?:[,.]\d+)?)\s*%", all_text)
        ]
        percentages = [value for value in percentages if value is not None]
        if rain_probability is None and percentages:
            rain_probability = percentages[0]
        if cloudiness is None and len(percentages) >= 3:
            cloudiness = percentages[2]
        if uv_index is None:
            uv_match = re.search(r"(\d+)\s*[-–]\s*(?:нисък|умерен|висок|много висок)", all_text, re.I)
            uv_index = number(uv_match.group(1)) if uv_match else None
        if precipitation is None:
            mm_match = re.search(r"(\d+(?:[,.]\d+)?)\s*mm", all_text, re.I)
            precipitation = number(mm_match.group(1)) if mm_match else None

        row = {
            "datetime": date_text,
            "condition": condition_to_ha(raw, 12),
            "condition_raw": raw,
            "temperature_low": temp_values[0],
            "temperature": temp_values[1] if len(temp_values) > 1 else temp_values[0],
            "wind_speed": wind,
            "precipitation_probability": rain_probability,
            "precipitation": precipitation,
            "cloudiness": cloudiness,
            "uv_index": uv_index,
        }
        result.append({
            key: value for key, value in row.items()
            if value is not None and value != ""
        })

    # Current Sinoptik markup also exposes each forecast day as a link.
    # Link class names and URL patterns change, so identify these rows by
    # their Bulgarian weekday/date and the two temperature values instead.
    if not result:
        weekday_pattern = (
            r"(?:Понеделник|Вторник|Сряда|Четвъртък|Петък|Събота|Неделя)"
            r"\s+\d{1,2}\s+[а-яА-Я]+"
        )
        for link in soup.find_all("a"):
            row_text = text(link)
            date_match = re.search(weekday_pattern, row_text, re.IGNORECASE)
            if not date_match:
                continue
            temp_matches = re.findall(
                r"([−-]?\s*\d+(?:[,.]\d+)?)\s*°",
                row_text.replace("\u2212", "-")
            )
            if len(temp_matches) < 2:
                continue
            values = [number(value.replace(" ", "")) for value in temp_matches[:2]]
            if any(value is None for value in values):
                continue
            raw = ""
            icon = link.find("img")
            if icon:
                raw = icon.get("alt") or icon.get("title") or ""
            if not raw:
                for phrase in sorted(CONDITION_MAP, key=len, reverse=True):
                    if phrase in row_text.lower():
                        raw = phrase
                        break
            wind_match = re.search(r"(\d+(?:[,.]\d+)?)\s*m/s", row_text, re.I)
            mm_match = re.search(r"(\d+(?:[,.]\d+)?)\s*mm", row_text, re.I)
            percent_values = [
                number(value) for value in re.findall(r"(\d+(?:[,.]\d+)?)\s*%", row_text)
            ]
            percent_values = [value for value in percent_values if value is not None]
            uv_match = re.search(
                r"(\d+)\s*[-–]\s*(?:нисък|умерен|висок|много висок)",
                row_text, re.I
            )
            result.append({
                "datetime": date_match.group(0),
                "condition": condition_to_ha(raw, 12),
                "condition_raw": raw,
                "temperature_low": values[0],
                "temperature": values[1],
                "wind_speed": number(wind_match.group(1)) if wind_match else None,
                "precipitation_probability": percent_values[0] if percent_values else None,
                "precipitation": number(mm_match.group(1)) if mm_match else None,
                "cloudiness": percent_values[2] if len(percent_values) >= 3 else None,
                "uv_index": number(uv_match.group(1)) if uv_match else None,
            })
        result = [
            {key: value for key, value in row.items() if value is not None and value != ""}
            for row in result
        ]
    return result
