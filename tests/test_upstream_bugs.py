"""Bugs found in upstream 2.4.0, each reproduced before the fix (fork)."""

from __future__ import annotations

import logging
from datetime import timedelta
from typing import TYPE_CHECKING
from unittest.mock import patch

import pytest
from homeassistant.const import CONF_NAME
from homeassistant.setup import async_setup_component
from pytest_homeassistant_custom_component.common import async_fire_time_changed
from pytest_homeassistant_custom_component.components.recorder.common import (
    async_wait_recording_done,
)
from voluptuous import Invalid

from custom_components.average.const import (
    CONF_DURATION,
    CONF_END,
    CONF_START,
    DOMAIN,
)
from custom_components.average.sensor import check_period_keys

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant

ENTITY = "sensor.avg"


@pytest.fixture(autouse=True)
def _auto_enable_custom_integrations(recorder_mock, enable_custom_integrations) -> None:
    """Override conftest: the recorder must come before hass."""


async def _yaml(hass: HomeAssistant, **config: object) -> None:
    assert await async_setup_component(
        hass, "sensor", {"sensor": [{"platform": DOMAIN, CONF_NAME: "avg", **config}]}
    )
    await hass.async_block_till_done()
    await hass.async_start()
    await hass.async_block_till_done()


async def _record(  # noqa: PLR0913, PLR0917
    hass: HomeAssistant, freezer, entity_id, state, attrs, minutes
) -> None:
    hass.states.async_set(entity_id, state, attrs)
    await async_wait_recording_done(hass)
    freezer.tick(timedelta(minutes=minutes))


# 1: climate/weather keep the temperature in an attribute; the period average
#    only saw state changes, so attribute-only updates were lost.
async def test_period_counts_attribute_only_updates(hass: HomeAssistant, freezer):
    """A climate entity staying on "heat" while its temperature changes."""
    await _record(hass, freezer, "climate.x", "heat", {"current_temperature": 20}, 5)
    await _record(hass, freezer, "climate.x", "heat", {"current_temperature": 30}, 5)
    # window starts 2 min before the first value, counted from there: (20*7+30*5)/12
    await _yaml(hass, entities=["climate.x"], duration={"minutes": 12})
    assert float(hass.states.get(ENTITY).state) == pytest.approx(24.17, abs=0.05)


# 2: a weather entity may use its own temperature unit.
async def test_weather_uses_its_own_unit(hass: HomeAssistant):
    """68 °F from a weather entity is 20 °C, not 68 °C."""
    hass.states.async_set(
        "weather.x", "sunny", {"temperature": 68, "temperature_unit": "°F"}
    )
    await _yaml(hass, entities=["weather.x"])
    assert hass.states.get(ENTITY).state == "20.0"


# 3a: the first history entry was counted twice.
async def test_count_single_reading(hass: HomeAssistant, freezer):
    """One reading in the window counts once."""
    await _record(hass, freezer, "sensor.a", "20", {}, 5)
    await _yaml(hass, entities=["sensor.a"], duration={"minutes": 15})
    assert hass.states.get(ENTITY).attributes["count"] == 1


# 3b: a source without history logged a warning on every poll.
async def test_missing_history_warns_once(hass: HomeAssistant, freezer, caplog):
    """Warn once per source, not every 30 s."""
    hass.states.async_set("sensor.a", "20")
    with patch(
        "custom_components.average.sensor.history.state_changes_during_period",
        return_value={},
    ):
        await _yaml(hass, entities=["sensor.a"], duration={"minutes": 15})
        for _ in range(3):
            freezer.tick(timedelta(seconds=31))
            async_fire_time_changed(hass)
            await hass.async_block_till_done()
    warnings = [
        r
        for r in caplog.records
        if r.levelno == logging.WARNING and "Historical data not found" in r.message
    ]
    assert len(warnings) == 1


# 3c: implicit string concatenation garbled the error message.
def test_period_keys_message():
    """The message lists the keys once, separated by commas."""
    with pytest.raises(Invalid) as err:
        check_period_keys({CONF_START: 1})
    assert "start, end, duration" in str(err.value)
    assert "durationstart" not in str(err.value)


# 4a: a naive time string from a template aborted every update.
async def test_naive_start_time(hass: HomeAssistant, freezer):
    """A start template without time zone is taken as local time."""
    await _record(hass, freezer, "sensor.a", "20", {}, 5)
    await _yaml(
        hass,
        entities=["sensor.a"],
        start="{{ (now() - timedelta(minutes=10)).strftime('%Y-%m-%d %H:%M:%S') }}",
        duration={"minutes": 10},
    )
    assert hass.states.get(ENTITY).state == "20.0"


# 4b: before the period starts, the sensor showed the current value.
async def test_period_in_future_has_no_value(hass: HomeAssistant, caplog):
    """After a restart before the period starts there is no average yet."""
    hass.states.async_set("sensor.a", "20")
    await _yaml(
        hass,
        entities=["sensor.a"],
        start="{{ now() + timedelta(hours=1) }}",
        duration={"hours": 1},
    )
    assert hass.states.get(ENTITY).state == "unavailable"
    assert "Update for sensor.avg fails" not in caplog.text


# 4c: for a period that has ended, trending_towards extrapolated past its end.
async def test_trend_of_finished_period(hass: HomeAssistant, freezer):
    """A finished period trends towards its own average."""
    await _record(hass, freezer, "sensor.a", "10", {}, 30)
    await _record(hass, freezer, "sensor.a", "20", {}, 90)
    # window: 20 min at 10, then 40 min at 20 -> 16.67
    await _yaml(
        hass,
        entities=["sensor.a"],
        start="{{ now() - timedelta(minutes=110) }}",
        end="{{ now() - timedelta(minutes=50) }}",
    )
    state = hass.states.get(ENTITY)
    assert float(state.state) == pytest.approx(16.67, abs=0.05)
    assert state.attributes["trending_towards"] == pytest.approx(16.67, abs=0.05)


@pytest.mark.parametrize("key", [CONF_START, CONF_END])
async def test_template_none_does_not_crash(hass: HomeAssistant, key: str, caplog):
    """A template rendering none is logged, the update does not crash."""
    hass.states.async_set("sensor.a", "20")
    await _yaml(
        hass, entities=["sensor.a"], **{key: "{{ none }}", CONF_DURATION: {"hours": 1}}
    )
    assert "Update for sensor.avg fails" not in caplog.text
    assert "Parsing error" in caplog.text


@pytest.mark.parametrize(("minutes", "expected"), [(15, 13.33), (25, 10.0)])
async def test_undefined_first_value_counts_from_its_time(
    hass: HomeAssistant, freezer, minutes: int, expected: float
):
    """process_undef_as: an unavailable start counts as that value, as upstream."""
    # 15 min: the window starts inside the unavailable stretch (5 min at 0, 10 at 20).
    # 25 min: the first entry lies after the window start, it counts from its own time.
    await _record(hass, freezer, "sensor.a", "unavailable", {}, 10)
    await _record(hass, freezer, "sensor.a", "20", {}, 10)
    await _yaml(
        hass, entities=["sensor.a"], duration={"minutes": minutes}, process_undef_as=0
    )
    assert float(hass.states.get(ENTITY).state) == pytest.approx(expected, abs=0.05)


async def test_unknown_unit_logged_once(hass: HomeAssistant, freezer, caplog):
    """YAML over a period: a source without unit logs once, not per entry and poll."""
    hass.states.async_set(
        "sensor.t", "20", {"device_class": "temperature", "unit_of_measurement": "°C"}
    )
    for value in ("20", "21", "22"):
        await _record(
            hass, freezer, "sensor.x", value, {"device_class": "temperature"}, 1
        )
    await _yaml(hass, entities=["sensor.t", "sensor.x"], duration={"minutes": 15})
    for _ in range(3):
        freezer.tick(timedelta(seconds=31))
        async_fire_time_changed(hass)
        await hass.async_block_till_done()
    assert caplog.text.count("Unknown temperature unit") == 1
