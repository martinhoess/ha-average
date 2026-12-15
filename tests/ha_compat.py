"""
Pytest plugin, loaded first via `-p tests.ha_compat` (see pyproject.toml).

pytest-homeassistant-custom-component 0.13.375 targets HA 2026.10. On HA 2026.12:
- HA aliases httpx to httpx2 on import, failing once respx (phcc plugin) loaded httpx;
- `_clear_logger_overwrites` moved to `logger.helpers`, phcc imports it from `logger`.
"""

import homeassistant  # noqa: F401  # must come before any httpx import
import homeassistant.components.logger as _logger

if not hasattr(_logger, "_clear_logger_overwrites"):
    from homeassistant.components.logger.helpers import _clear_logger_overwrites

    _logger._clear_logger_overwrites = _clear_logger_overwrites
