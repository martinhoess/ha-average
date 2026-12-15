"""Tests for the fork: UI setup and source validation."""

from __future__ import annotations

from datetime import timedelta
from typing import TYPE_CHECKING, Any

import pytest
from homeassistant import config_entries
from homeassistant.const import CONF_ENTITIES, CONF_NAME, STATE_UNAVAILABLE
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import issue_registry as ir
from homeassistant.setup import async_setup_component
from homeassistant.util.unit_system import US_CUSTOMARY_SYSTEM
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_fire_time_changed,
)
from pytest_homeassistant_custom_component.components.recorder.common import (
    async_wait_recording_done,
)

from custom_components.average.const import (
    CONF_DURATION,
    CONF_MAX_AGE,
    CONF_PRECISION,
    DOMAIN,
)

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant

TEMP = {"device_class": "temperature", "unit_of_measurement": "°C"}
HUM = {"device_class": "humidity", "unit_of_measurement": "%"}
ENTITY = "sensor.avg"


@pytest.fixture(autouse=True)
def _auto_enable_custom_integrations(recorder_mock, enable_custom_integrations) -> None:
    """Override conftest: the recorder must come before hass."""


@pytest.fixture(autouse=True)
async def _running(hass: HomeAssistant) -> None:
    """Entries in real life are added while HA runs; periods need the recorder."""
    await hass.async_start()
    await hass.async_block_till_done()


def _set(hass: HomeAssistant, values: dict, attrs: dict = TEMP) -> None:
    for entity_id, value in values.items():
        hass.states.async_set(entity_id, value, attrs)


async def _setup(
    hass: HomeAssistant, sources: list[str], **options: Any
) -> MockConfigEntry:
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="avg",
        options={
            CONF_NAME: "avg",
            CONF_ENTITIES: sources,
            CONF_PRECISION: 1,
            **options,
        },
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


async def _tick(hass: HomeAssistant, freezer, minutes: float) -> None:
    freezer.tick(timedelta(minutes=minutes))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()


async def test_config_and_options_flow(hass: HomeAssistant) -> None:
    """The UI creates an entry and the options flow changes it."""
    _set(hass, {"sensor.a": "20", "sensor.b": "21"})
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    assert result["type"] is FlowResultType.FORM
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {CONF_NAME: "avg", CONF_ENTITIES: ["sensor.a", "sensor.b"]},
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert hass.states.get(ENTITY).state == "20.5"

    entry = hass.config_entries.async_entries(DOMAIN)[0]
    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {
            CONF_ENTITIES: ["sensor.a"],
            CONF_PRECISION: 0,
            CONF_MAX_AGE: 0,
            CONF_DURATION: {"minutes": 15},
        },
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert entry.options[CONF_DURATION] == {"minutes": 15}
    state = hass.states.get(ENTITY)
    assert state.state == "20"
    assert state.attributes["sources"] == ["sensor.a"]


async def test_outlier_dropped_with_three_sources(hass: HomeAssistant) -> None:
    """A source far from the median of three or more is dropped."""
    _set(hass, {"sensor.a": "20", "sensor.b": "21", "sensor.c": "26.5"})
    await _setup(hass, ["sensor.a", "sensor.b", "sensor.c"])
    state = hass.states.get(ENTITY)
    assert state.state == "20.5"
    assert state.attributes["used_sources"] == ["sensor.a", "sensor.b"]
    assert state.attributes["rejected_sources"]["sensor.c"].startswith("outlier")
    assert state.attributes["max_value"] == 21


async def test_out_of_range_and_missing_value(hass: HomeAssistant) -> None:
    """Implausible and non-numeric values do not count."""
    _set(hass, {"sensor.a": "20", "sensor.b": "-80", "sensor.c": "unavailable"})
    await _setup(hass, ["sensor.a", "sensor.b", "sensor.c", "sensor.gone"])
    state = hass.states.get(ENTITY)
    assert state.state == "20.0"
    rejected = state.attributes["rejected_sources"]
    assert rejected["sensor.b"].startswith("out of range")
    assert rejected["sensor.c"] == "no value: unavailable"
    assert rejected["sensor.gone"] == "not found"
    assert state.attributes["min_value"] == 20


async def test_two_sources_only_warn(hass: HomeAssistant) -> None:
    """With two sources the wrong one is unknown: keep both, warn."""
    _set(hass, {"sensor.a": "60", "sensor.b": "80"}, HUM)
    await _setup(hass, ["sensor.a", "sensor.b"])
    state = hass.states.get(ENTITY)
    assert state.state == "70.0"
    assert state.attributes["warning"].startswith("sources differ by 20")
    assert "rejected_sources" not in state.attributes


async def test_stale_source_dropped_without_state_change(
    hass: HomeAssistant, freezer
) -> None:
    """A hung source is noticed by time, not only by a state change."""
    _set(hass, {"sensor.a": "20", "sensor.b": "22"})
    await _setup(hass, ["sensor.a", "sensor.b"])  # temperature default: 360 min
    await _tick(hass, freezer, 350)
    _set(hass, {"sensor.a": "20.2"})
    await _tick(hass, freezer, 15)
    state = hass.states.get(ENTITY)
    assert state.state == "20.2"
    assert state.attributes["rejected_sources"]["sensor.b"].startswith("stale")


async def test_max_age_off_by_default_for_other_classes(
    hass: HomeAssistant, freezer
) -> None:
    """Without a known device class there is no age limit unless set."""
    _set(hass, {"sensor.a": "5", "sensor.b": "7"}, {})
    await _setup(hass, ["sensor.a", "sensor.b"])
    await _tick(hass, freezer, 60 * 24)
    assert hass.states.get(ENTITY).state == "6.0"


async def test_max_age_option_overrides_default(hass: HomeAssistant, freezer) -> None:
    """An explicit max age wins over the device-class default."""
    _set(hass, {"sensor.a": "60", "sensor.b": "62"}, HUM)
    await _setup(hass, ["sensor.a", "sensor.b"], **{CONF_MAX_AGE: 30})
    await _tick(hass, freezer, 25)
    _set(hass, {"sensor.a": "61"}, HUM)
    await _tick(hass, freezer, 10)
    state = hass.states.get(ENTITY)
    assert state.state == "61.0"
    assert state.attributes["rejected_sources"]["sensor.b"].startswith("stale")


async def test_no_valid_source_raises_issue_after_delay(
    hass: HomeAssistant, freezer
) -> None:
    """No issue right after a restart, one after 15 min, gone on recovery."""
    _set(hass, {"sensor.a": "unknown", "sensor.b": "unknown"})
    entry = await _setup(hass, ["sensor.a", "sensor.b"])
    issue_id = f"no_valid_source_{entry.entry_id}"
    issues = ir.async_get(hass)

    assert hass.states.get(ENTITY).state == STATE_UNAVAILABLE
    await _tick(hass, freezer, 5)
    assert issues.async_get_issue(DOMAIN, issue_id) is None

    await _tick(hass, freezer, 11)
    issue = issues.async_get_issue(DOMAIN, issue_id)
    assert issue is not None
    assert issue.config_entry_id == entry.entry_id

    _set(hass, {"sensor.a": "19"})
    await hass.async_block_till_done()
    await _tick(hass, freezer, 1)
    assert hass.states.get(ENTITY).state == "19.0"
    assert issues.async_get_issue(DOMAIN, issue_id) is None


async def test_unload_removes_issue(hass: HomeAssistant, freezer) -> None:
    """Removing the entry does not leave its issue behind."""
    _set(hass, {"sensor.a": "unknown"})
    entry = await _setup(hass, ["sensor.a"])
    await _tick(hass, freezer, 1)
    await _tick(hass, freezer, 16)
    issue_id = f"no_valid_source_{entry.entry_id}"
    assert ir.async_get(hass).async_get_issue(DOMAIN, issue_id) is not None
    assert await hass.config_entries.async_remove(entry.entry_id)
    await hass.async_block_till_done()
    assert ir.async_get(hass).async_get_issue(DOMAIN, issue_id) is None


async def test_yaml_without_validate_keeps_upstream_behaviour(
    hass: HomeAssistant,
) -> None:
    """YAML without `validate` averages everything, as upstream does."""
    _set(hass, {"sensor.a": "20", "sensor.b": "21", "sensor.c": "35"})
    assert await async_setup_component(
        hass,
        "sensor",
        {
            "sensor": [
                {
                    "platform": DOMAIN,
                    "name": "avg",
                    CONF_ENTITIES: ["sensor.a", "sensor.b", "sensor.c"],
                }
            ]
        },
    )
    await hass.async_block_till_done()
    state = hass.states.get(ENTITY)
    assert state.state == "25.33"
    assert "rejected_sources" not in state.attributes


async def test_no_majority_keeps_all_and_warns(hass: HomeAssistant) -> None:
    """Two pairs far apart: nothing is dropped, the sensor stays available."""
    _set(
        hass,
        {"sensor.a": "16", "sensor.b": "16.5", "sensor.c": "27", "sensor.d": "27.5"},
    )
    await _setup(hass, ["sensor.a", "sensor.b", "sensor.c", "sensor.d"])
    state = hass.states.get(ENTITY)
    assert state.state == "21.8"
    assert "rejected_sources" not in state.attributes
    assert state.attributes["warning"] == "sources differ by 11.5"


async def test_office_spread_kept(hass: HomeAssistant) -> None:
    """Sources spread over one room (20/20/26/26.5) all count with the 5 K default."""
    _set(
        hass, {"sensor.a": "20", "sensor.b": "20", "sensor.c": "26", "sensor.d": "26.5"}
    )
    await _setup(hass, ["sensor.a", "sensor.b", "sensor.c", "sensor.d"])
    state = hass.states.get(ENTITY)
    assert state.state == "23.1"
    assert "rejected_sources" not in state.attributes


async def test_source_without_unit_does_not_break_the_rest(hass: HomeAssistant) -> None:
    """A temperature source without a unit is rejected, the others still count."""
    _set(hass, {"sensor.a": "20", "sensor.c": "22"})
    hass.states.async_set("sensor.b", "21", {"device_class": "temperature"})
    await _setup(hass, ["sensor.a", "sensor.b", "sensor.c"])
    state = hass.states.get(ENTITY)
    assert state.state == "21.0"
    assert state.attributes["rejected_sources"] == {"sensor.b": "unknown unit: None"}


@pytest.mark.parametrize(
    "order",
    [
        ["sensor.t", "sensor.h1", "sensor.h2", "sensor.h3"],
        ["sensor.h1", "sensor.t", "sensor.h2", "sensor.h3"],
    ],
)
async def test_device_class_independent_of_order(
    hass: HomeAssistant, order: list[str]
) -> None:
    """The limits come from a source with a device class, whatever comes first."""
    hass.states.async_set("sensor.t", "60", {})
    _set(hass, {"sensor.h1": "150", "sensor.h2": "61", "sensor.h3": "62"}, HUM)
    await _setup(hass, order)
    state = hass.states.get(ENTITY)
    assert state.attributes["rejected_sources"]["sensor.h1"].startswith("out of range")
    assert state.state == "61.0"


async def test_close_sources_no_warning(hass: HomeAssistant) -> None:
    """Three sources within the limit of the median: no warning, nothing dropped."""
    _set(hass, {"sensor.a": "20", "sensor.b": "24", "sensor.c": "28"})
    await _setup(hass, ["sensor.a", "sensor.b", "sensor.c"])
    state = hass.states.get(ENTITY)
    assert state.state == "24.0"
    assert "warning" not in state.attributes
    assert "rejected_sources" not in state.attributes


async def test_issue_lists_reasons(hass: HomeAssistant, freezer) -> None:
    """Attributes are hidden while unavailable, so the issue names the reasons."""
    _set(hass, {"sensor.a": "95", "sensor.b": "unavailable"})
    entry = await _setup(hass, ["sensor.a", "sensor.b"])
    await _tick(hass, freezer, 1)
    await _tick(hass, freezer, 16)
    issue = ir.async_get(hass).async_get_issue(
        DOMAIN, f"no_valid_source_{entry.entry_id}"
    )
    assert issue.translation_placeholders["sources"] == (
        "sensor.a: out of range: 95.0; sensor.b: no value: unavailable"
    )


async def test_stale_reason_is_stable(hass: HomeAssistant, freezer) -> None:
    """A hung source must not rewrite the sensor state every poll."""
    _set(hass, {"sensor.a": "20", "sensor.b": "22"})
    await _setup(hass, ["sensor.a", "sensor.b"], **{CONF_MAX_AGE: 30})
    await _tick(hass, freezer, 25)
    _set(
        hass, {"sensor.a": "20"}, {**TEMP, "x": 1}
    )  # attribute change: new report, same value
    await _tick(hass, freezer, 10)
    first = hass.states.get(ENTITY)
    assert first.attributes["rejected_sources"]["sensor.b"].startswith("stale since")
    await _tick(hass, freezer, 5)
    assert hass.states.get(ENTITY).last_updated == first.last_updated


async def test_period_skips_implausible_reading(hass: HomeAssistant, freezer) -> None:
    """A spike inside the averaging window does not count."""
    _set(hass, {"sensor.a": "20"})
    await async_wait_recording_done(hass)
    freezer.tick(timedelta(minutes=5))
    _set(hass, {"sensor.a": "500"})
    await async_wait_recording_done(hass)
    freezer.tick(timedelta(minutes=5))
    _set(hass, {"sensor.a": "22"})
    await async_wait_recording_done(hass)
    freezer.tick(timedelta(minutes=5))
    await _setup(hass, ["sensor.a"], **{CONF_DURATION: {"minutes": 15}})
    state = hass.states.get(ENTITY)
    assert 20 <= float(state.state) <= 22
    assert state.attributes["max_value"] == 22


async def test_fahrenheit_defaults(hass: HomeAssistant) -> None:
    """Device-class limits follow the HA temperature unit."""
    hass.config.units = US_CUSTOMARY_SYSTEM
    attrs = {"device_class": "temperature", "unit_of_measurement": "°F"}
    values = {
        "sensor.a": "68",
        "sensor.b": "70",
        "sensor.c": "78",
        "sensor.e": "70",
        "sensor.d": "150",
    }
    _set(hass, values, attrs)
    await _setup(hass, list(values))
    rejected = hass.states.get(ENTITY).attributes["rejected_sources"]
    assert rejected["sensor.d"].startswith("out of range")  # above 140 °F (60 °C)
    # 8 °F from median 70: outlier only if 5 K became 9 °F, not 5 °F
    assert "sensor.c" not in rejected
