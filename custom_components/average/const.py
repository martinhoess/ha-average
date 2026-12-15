"""
The Average Sensor.

For more details about this sensor, please refer to the documentation at
https://github.com/Limych/ha-average/
"""

from datetime import timedelta
from typing import Final

from homeassistant.const import Platform

# Base component constants
NAME: Final = "Average Sensor"
DOMAIN: Final = "average"
VERSION: Final = "2.4.0.101"
ISSUE_URL: Final = "https://github.com/martinhoess/ha-average/issues"

STARTUP_MESSAGE: Final = f"""
-------------------------------------------------------------------
{NAME}
Version: {VERSION}
This is a custom integration!
If you have ANY issues with this you need to open an issue here:
{ISSUE_URL}
-------------------------------------------------------------------
"""

PLATFORMS: Final = [
    Platform.SENSOR,
]

# Configuration and options
CONF_START: Final = "start"
CONF_END: Final = "end"
CONF_DURATION: Final = "duration"
CONF_PRECISION: Final = "precision"
CONF_PERIOD_KEYS: Final = [CONF_START, CONF_END, CONF_DURATION]
CONF_PROCESS_UNDEF_AS: Final = "process_undef_as"
# Fork: source validation
CONF_VALIDATE: Final = "validate"
CONF_MIN_VALUE: Final = "min_value"
CONF_MAX_VALUE: Final = "max_value"
CONF_MAX_DEVIATION: Final = "max_deviation"
CONF_MAX_AGE: Final = "max_age"

# Defaults
DEFAULT_NAME: Final = "Average"
DEFAULT_PRECISION: Final = 2
# Defaults by device class: (min, max, max deviation from the median, max age in min).
# Max age: many integrations do not write an unchanged value, so a steady value looks
# like a hung source. Longest steady stretch of healthy
# sensors over 7 days: indoor temperature 243 min, humidity 523 min.
# Max deviation: sources spread over one room differed by up to 4.2 K in normal use.
DEFAULT_LIMITS: Final = {
    "temperature": (-40.0, 60.0, 5.0, 360),  # °C, converted to the HA unit
    "humidity": (0.0, 100.0, 10.0, 720),
}
ISSUE_DELAY: Final = timedelta(
    minutes=15
)  # sources stay unknown for minutes after a restart

# Attributes
ATTR_START: Final = "start"
ATTR_END: Final = "end"
ATTR_SOURCES: Final = "sources"
ATTR_COUNT_SOURCES: Final = "count_sources"
ATTR_AVAILABLE_SOURCES: Final = "available_sources"
ATTR_COUNT: Final = "count"
ATTR_MIN_VALUE: Final = "min_value"
ATTR_MAX_VALUE: Final = "max_value"
ATTR_TRENDING_TOWARDS: Final = "trending_towards"
ATTR_USED_SOURCES: Final = "used_sources"
ATTR_REJECTED_SOURCES: Final = "rejected_sources"
ATTR_WARNING: Final = "warning"
#
ATTR_TO_PROPERTY: Final = [
    ATTR_START,
    ATTR_END,
    ATTR_SOURCES,
    ATTR_COUNT_SOURCES,
    ATTR_AVAILABLE_SOURCES,
    ATTR_COUNT,
    ATTR_MAX_VALUE,
    ATTR_MIN_VALUE,
    ATTR_TRENDING_TOWARDS,
    ATTR_USED_SOURCES,
    ATTR_REJECTED_SOURCES,
    ATTR_WARNING,
]


UPDATE_MIN_TIME: Final = timedelta(seconds=20)
