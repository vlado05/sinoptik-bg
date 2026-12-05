import sys
from pathlib import Path

from bs4 import BeautifulSoup

sys.path.insert(0, str(Path(__file__).parents[1] / "custom_components" / "sinoptik_bg"))
from parser import condition_to_ha, parse_current, parse_daily, parse_hourly


def test_current_conditions_and_labelled_values():
    soup = BeautifulSoup("""
    <h1 class="currentCity">Пловдив</h1>
    <span class="wfCurrentTemp">-1°</span>
    <div class="wfCurrentWindContainer"><strong>Ясно</strong></div>
    <span class="wfCurrentFeelTemp"><span>-3°</span></span>
    <span class="wfCurrentWind">2 m/s</span>
    <div class="wfCurrentWrapper">
      <span class="wfCurrentHeading">Атмосферно налягане:</span>
      <span class="wfCurrentValue">1033.7 hPa</span>
    </div>
    <div class="wfCurrentWrapper">
      <span class="wfCurrentHeading">Влажност:</span>
      <span class="wfCurrentValue">61%</span>
    </div>
    """, "html.parser")
    result = parse_current(soup)
    assert result["temperature"] == -1
    assert result["feels_like"] == -3
    assert result["wind_speed"] == 2
    assert result["pressure"] == 1033.7
    assert result["humidity"] == 61
    assert result["condition"] == "clear-night"


def test_hourly_keeps_only_full_hours_and_parses_details():
    soup = BeautifulSoup("""
    <div id="wfTabHourlyContentSlide">
      <div class="wfByHour">
        <span class="wfByHourHour">21:00</span>
        <span class="wfByHourTemp">0°</span>
        <span class="wfByHourFeelTemp">-2°</span>
        <span class="wfByHourCond">Предимно облачно</span>
        <span class="wfByHourWind">2 m/s</span>
        <span class="wfByHourRainValue">5%</span>
        <span class="wfByHourHumidity">63%</span>
        <span class="wfByHourCloudiness">92%</span>
      </div>
      <div class="wfByHour">
        <span class="wfByHourHour">21:15</span>
        <span class="wfByHourTemp">-1°</span>
      </div>
    </div>
    """, "html.parser")
    result = parse_hourly(soup)
    assert len(result) == 1
    assert result[0]["temperature"] == 0
    assert result[0]["feels_like"] == -2
    assert result[0]["precipitation_probability"] == 5
    assert result[0]["humidity"] == 63
    assert result[0]["cloudiness"] == 92


def test_daily_min_max_and_condition():
    soup = BeautifulSoup("""
    <a class="wf5dayRight">
      <span class="wf5dayRightDay">Събота 5 декември</span>
      <span class="wf5dayRightTemp">-4° | <span>3°</span></span>
      <strong class="wf5dayRightCond">Предимно облачно</strong>
      <span class="wf5dayRightWind">3 m/s</span>
      <span class="wf5dayRightRainValue">3%</span>
      <span class="wf5dayRightCloudinessValue">82%</span>
      <span class="wf5dayRightUvValue">1 - нисък</span>
    </a>
    """, "html.parser")
    result = parse_daily(soup)
    assert len(result) == 1
    assert result[0]["temperature_low"] == -4
    assert result[0]["temperature"] == 3
    assert result[0]["condition"] == "cloudy"
    assert result[0]["uv_index"] == 1



def test_daily_fallback_parses_cards_with_changed_class_names():
    soup = BeautifulSoup("""
    <a href="/plovdiv-bulgaria-100728193/5-days/1" class="forecast-card">
      <span class="forecastDay">Събота 5 декември</span>
      <span class="forecastTemp">-4° | 3°</span>
      <img alt="Предимно облачно" />
      <span class="forecastWind">3 m/s</span>
      <span class="forecastRainValue">3%</span>
      <span class="forecastCloudinessValue">82%</span>
      <span class="forecastUvValue">1 - нисък</span>
    </a>
    """, "html.parser")
    result = parse_daily(soup)
    assert len(result) == 1
    assert result[0]["datetime"] == "Събота 5 декември"
    assert result[0]["temperature_low"] == -4
    assert result[0]["temperature"] == 3
    assert result[0]["condition"] == "cloudy"
    assert result[0]["wind_speed"] == 3
    assert result[0]["precipitation_probability"] == 3
    assert result[0]["cloudiness"] == 82
    assert result[0]["uv_index"] == 1



def test_daily_forecast_from_day_links_without_known_classes():
    soup = BeautifulSoup("""
    <div>
      <a href="#day1">Събота 5 декември -5°3° Предимно облачно
        3 m/s лек полъх 11% 0.4 mm 0% 87% 1 - нисък
      </a>
      <a href="#day2">Неделя 6 декември -3°3° Предимно слънчево
        4 m/s слаб 20% 0.3 mm 0% 41% 1 - нисък
      </a>
    </div>
    """, "html.parser")
    result = parse_daily(soup)
    assert len(result) == 2
    assert result[0]["temperature_low"] == -5
    assert result[0]["temperature"] == 3
    assert result[0]["condition"] == "cloudy"
    assert result[0]["wind_speed"] == 3
    assert result[0]["precipitation_probability"] == 11
    assert result[0]["precipitation"] == 0.4
    assert result[0]["cloudiness"] == 87
    assert result[0]["uv_index"] == 1


def test_thunderstorms_are_not_downgraded_to_rain():
    assert condition_to_ha("Облачно, дъжд с гръмотевици", 15) == "lightning-rainy"


def test_current_values_from_parallel_sinoptik_value_list():
    soup = BeautifulSoup("""
    <div class="wfCurrentWrapper">
      <span class="wfCurrentHeading">Вероятност за валежи:</span>
      <span class="wfCurrentValue">&nbsp;</span>
    </div>
    <div class="wfCurrentWrapper">
      <span class="wfCurrentHeading">Количество валежи:</span>
      <span class="wfCurrentValue">&nbsp;</span>
    </div>
    <div class="wfCurrentWrapper">
      <span class="wfCurrentHeading">Вероятност за буря:</span>
      <span class="wfCurrentValue">&nbsp;</span>
    </div>
    <div class="wfCurrentWrapper">
      <span class="wfCurrentHeading">Облачност:</span>
      <span class="wfCurrentValue"></span>
    </div>
    <div class="wfCurrentWrapper">
      <span class="wfCurrentHeading">UV индекс:</span>
      <span class="wfCurrentValue">&nbsp;</span>
    </div>
    <span class="wfNonCurrentValue">2%</span>
    <span class="wfNonCurrentValue">0.0 mm</span>
    <span class="wfNonCurrentValue">0%</span>
    <span class="wfNonCurrentValue">60%</span>
    <span class="wfNonCurrentValue"><span>2 <span>- нисък</span></span></span>
    """, "html.parser")
    result = parse_current(soup)
    assert result["precipitation_probability"] == 2
    assert result["precipitation"] == 0
    assert result["storm_probability"] == 0
    assert result["cloudiness"] == 60
    assert result["uv_index"] == 2
