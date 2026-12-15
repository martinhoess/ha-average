#  Fork of Limych/ha-average: UI setup. Creative Commons BY-NC-SA 4.0 International
#  Public License (see LICENSE.md or https://creativecommons.org/licenses/by-nc-sa/4.0/)

"""Config flow for the Average Sensor (fork)."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, ClassVar

import probatio
from homeassistant.components.climate import DOMAIN as CLIMATE_DOMAIN
from homeassistant.components.sensor import DOMAIN as SENSOR_DOMAIN
from homeassistant.components.water_heater import DOMAIN as WATER_HEATER_DOMAIN
from homeassistant.components.weather import DOMAIN as WEATHER_DOMAIN
from homeassistant.const import CONF_ENTITIES, CONF_NAME
from homeassistant.core import callback
from homeassistant.helpers import selector
from homeassistant.helpers.schema_config_entry_flow import (
    SchemaConfigFlowHandler,
    SchemaFlowFormStep,
)

from .const import (
    CONF_DURATION,
    CONF_MAX_AGE,
    CONF_MAX_DEVIATION,
    CONF_MAX_VALUE,
    CONF_MIN_VALUE,
    CONF_PRECISION,
    DEFAULT_PRECISION,
    DOMAIN,
)

if TYPE_CHECKING:
    from collections.abc import Mapping


def _number(
    step: float | str = "any", minimum: float | None = None
) -> selector.NumberSelector:
    config = {"step": step, "mode": selector.NumberSelectorMode.BOX}
    if minimum is not None:
        config["min"] = minimum
    return selector.NumberSelector(selector.NumberSelectorConfig(**config))


OPTIONS_SCHEMA = probatio.Schema(
    {
        probatio.Required(CONF_ENTITIES): selector.EntitySelector(
            selector.EntitySelectorConfig(
                domain=[
                    SENSOR_DOMAIN,
                    WEATHER_DOMAIN,
                    CLIMATE_DOMAIN,
                    WATER_HEATER_DOMAIN,
                ],
                multiple=True,
            )
        ),
        probatio.Optional(CONF_DURATION): selector.DurationSelector(),
        probatio.Required(CONF_PRECISION, default=DEFAULT_PRECISION): _number(1, 0),
        # Empty: default by device class (temperature, humidity), see const.py
        probatio.Optional(CONF_MIN_VALUE): _number(),
        probatio.Optional(CONF_MAX_VALUE): _number(),
        probatio.Optional(CONF_MAX_DEVIATION): _number(minimum=0),
        probatio.Optional(CONF_MAX_AGE): _number(1, 0),
    }
)

CONFIG_SCHEMA = probatio.Schema(
    {probatio.Required(CONF_NAME): selector.TextSelector()}
).extend(OPTIONS_SCHEMA.schema)


class ConfigFlowHandler(SchemaConfigFlowHandler, domain=DOMAIN):
    """Handle a config or options flow for the Average Sensor."""

    config_flow: ClassVar = {"user": SchemaFlowFormStep(CONFIG_SCHEMA)}
    options_flow: ClassVar = {"init": SchemaFlowFormStep(OPTIONS_SCHEMA)}
    options_flow_reloads = True

    @callback
    def async_config_entry_title(self, options: Mapping[str, Any]) -> str:
        """Return config entry title."""
        return options[CONF_NAME]
