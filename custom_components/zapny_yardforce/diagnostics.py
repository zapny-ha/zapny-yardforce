"""What "Download diagnostics" puts in the file. Leaves out the account."""

from __future__ import annotations

from typing import Any

from homeassistant.core import HomeAssistant

from .coordinator import MowerConfigEntry, uses_cloud
from .local_log import log_path, read_log


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: MowerConfigEntry
) -> dict[str, Any]:
    """Return the options, the last values and the log of local attempts."""
    client = entry.runtime_data.coordinator.client
    cloud = uses_cloud(entry)
    return {
        "connection": "cloud" if cloud else "local",
        "options": dict(entry.options),
        "connected": client.connected,
        "online": client.online,
        "data": repr(client.data),
        "local_log": (
            await hass.async_add_executor_job(read_log, log_path(hass, entry))
            if cloud
            else []
        ),
    }
