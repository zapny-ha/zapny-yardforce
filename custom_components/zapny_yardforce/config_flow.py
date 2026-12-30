"""Setup dialog."""

from __future__ import annotations

from collections.abc import Mapping
import logging
from typing import Any

from homeassistant.components.sensor import SensorDeviceClass
from homeassistant.config_entries import (
    SOURCE_REAUTH,
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlowWithReload,
)
from homeassistant.const import (
    CONF_HOST,
    CONF_PASSWORD,
    CONF_PORT,
    CONF_USERNAME,
    UnitOfTime,
)
from homeassistant.core import callback
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.device_registry import format_mac
from homeassistant.helpers.selector import (
    EntityFilterSelectorConfig,
    EntitySelector,
    EntitySelectorConfig,
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)
import voluptuous as vol

from .const import (
    CONF_ALIAS,
    CONF_DRYING_TIME,
    CONF_LOCAL_HOST,
    CONF_MAC,
    CONF_MODEL,
    CONF_PASSWORD_HASH,
    CONF_RAIN_SENSOR,
    CONF_WEATHER,
    DOMAIN,
)
from .coordinator import create_client, uses_cloud
from .models import DEFAULT_MODEL, MODELS, entry_title, recognize_model
from .mowap import (
    DIRECT_HOST,
    DIRECT_PORT,
    AccountLockedError,
    MowerAuthError,
    MowerConnectionError,
    MowerOfflineError,
    MowerTimeoutError,
)
from .mowap.cloud import CloudAccount, sign_in

_LOGGER = logging.getLogger(__name__)

MODEL_SELECTOR = SelectSelector(
    SelectSelectorConfig(
        options=[SelectOptionDict(value=k, label=v) for k, v in MODELS.items()],
        mode=SelectSelectorMode.DROPDOWN,
    )
)
MODEL_SCHEMA = vol.Schema({vol.Required(CONF_MODEL): MODEL_SELECTOR})

LOCAL_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_HOST, default=DIRECT_HOST): cv.string,
        vol.Required(CONF_PORT, default=DIRECT_PORT): cv.port,
    }
)
CLOUD_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_USERNAME): TextSelector(
            TextSelectorConfig(autocomplete="username")
        ),
        vol.Required(CONF_PASSWORD): TextSelector(
            TextSelectorConfig(
                type=TextSelectorType.PASSWORD, autocomplete="current-password"
            )
        ),
    }
)
OPTIONS_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_MODEL, default=DEFAULT_MODEL): MODEL_SELECTOR,
        vol.Optional(CONF_RAIN_SENSOR): EntitySelector(
            EntitySelectorConfig(
                filter=[
                    EntityFilterSelectorConfig(domain="binary_sensor"),
                    EntityFilterSelectorConfig(
                        domain="sensor",
                        device_class=[
                            SensorDeviceClass.PRECIPITATION,
                            SensorDeviceClass.PRECIPITATION_INTENSITY,
                        ],
                    ),
                ]
            )
        ),
        vol.Optional(CONF_WEATHER): EntitySelector(
            EntitySelectorConfig(domain="weather")
        ),
        # Not zero, because a sensor that adds up the rain only shows that it rained.
        vol.Required(CONF_DRYING_TIME, default=120): NumberSelector(
            NumberSelectorConfig(
                min=15,
                max=1440,
                step=5,
                unit_of_measurement=UnitOfTime.MINUTES,
                mode=NumberSelectorMode.BOX,
            )
        ),
    }
)

# A cloud mower may also have an address, only for the log of local attempts.
CLOUD_OPTIONS_SCHEMA = OPTIONS_SCHEMA.extend({vol.Optional(CONF_LOCAL_HOST): cv.string})


class MowerConfigFlow(ConfigFlow, domain=DOMAIN):
    """Asks how to reach the mower and checks that it answers."""

    _username: str
    _account: CloudAccount
    _data: dict[str, Any]

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> MowerOptionsFlow:
        """Offer the options."""
        return MowerOptionsFlow()

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Choose the kind of connection."""
        return self.async_show_menu(step_id="user", menu_options=["cloud", "local"])

    async def async_step_local(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Add a mower by its address."""
        errors: dict[str, str] = {}
        if user_input is not None:
            self._async_abort_entries_match(user_input)
            if not (errors := await self._check(user_input)):
                self._abort_if_unique_id_configured(updates=user_input)
                self._data = user_input
                return await self.async_step_model()
        return self._form("local", LOCAL_SCHEMA, user_input, errors)

    async def async_step_cloud(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Sign in to the cloud."""
        errors: dict[str, str] = {}
        if user_input is not None and not (errors := await self._sign_in(user_input)):
            if self._account.mowers:
                return await self.async_step_mower()
            errors = {"base": "no_mowers"}
        return self._form("cloud", CLOUD_SCHEMA, user_input, errors)

    async def async_step_mower(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Choose a mower of the account. A single one is chosen right away."""
        mowers = {mac.hex(): name for mac, name in self._account.mowers.items()}
        if user_input is None and len(mowers) == 1:
            user_input = {CONF_MAC: next(iter(mowers))}
        errors: dict[str, str] = {}
        if user_input is not None:
            await self.async_set_unique_id(format_mac(user_input[CONF_MAC]))
            self._abort_if_unique_id_configured()
            data = self._cloud_data() | user_input
            if not (errors := await self._check(data)):
                self._data = data
                return await self.async_step_model()
        schema = vol.Schema(
            {vol.Required(CONF_MAC, default=next(iter(mowers))): vol.In(mowers)}
        )
        return self._form("mower", schema, user_input, errors)

    async def async_step_model(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Choose the model. The cloud may know it, the mower itself does not say."""
        if user_input is not None:
            return self.async_create_entry(
                title=entry_title(user_input), data=self._data, options=user_input
            )
        known = None
        if CONF_ALIAS in self._data:
            mac = bytes.fromhex(self._data[CONF_MAC])
            known = recognize_model(self._account.models.get(mac, ""))
        return self._form("model", MODEL_SCHEMA, known and {CONF_MODEL: known}, {})

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Change the address of a mower or the cloud account."""
        entry = self._get_reconfigure_entry()
        if uses_cloud(entry):
            return await self.async_step_account()
        errors: dict[str, str] = {}
        if user_input is not None and not (errors := await self._check(user_input)):
            if entry.unique_id and self.unique_id:
                self._abort_if_unique_id_mismatch(reason="another_mower")
            return self.async_update_reload_and_abort(
                entry, unique_id=self.unique_id or entry.unique_id, data=user_input
            )
        return self._form(
            "reconfigure", LOCAL_SCHEMA, user_input or dict(entry.data), errors
        )

    async def async_step_reauth(
        self, entry_data: Mapping[str, Any]
    ) -> ConfigFlowResult:
        """The cloud refused the account."""
        return await self.async_step_account()

    async def async_step_account(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Replace the cloud account of a mower."""
        entry: ConfigEntry = (
            self._get_reauth_entry()
            if self.source == SOURCE_REAUTH
            else self._get_reconfigure_entry()
        )
        errors: dict[str, str] = {}
        if user_input is not None and not (errors := await self._sign_in(user_input)):
            if bytes.fromhex(entry.data[CONF_MAC]) in self._account.mowers:
                return self.async_update_reload_and_abort(
                    entry, data_updates=self._cloud_data(), reason="account_updated"
                )
            errors = {"base": "mower_not_in_account"}
        return self._form(
            "account",
            CLOUD_SCHEMA,
            user_input or {CONF_USERNAME: entry.data[CONF_USERNAME]},
            errors,
        )

    def _form(
        self,
        step_id: str,
        schema: vol.Schema,
        values: dict[str, Any] | None,
        errors: dict[str, str],
    ) -> ConfigFlowResult:
        return self.async_show_form(
            step_id=step_id,
            data_schema=self.add_suggested_values_to_schema(schema, values),
            errors=errors,
        )

    def _cloud_data(self) -> dict[str, str]:
        """The account without the password itself."""
        return {
            CONF_USERNAME: self._username,
            CONF_ALIAS: self._account.alias,
            CONF_PASSWORD_HASH: self._account.password_hash,
        }

    async def _sign_in(self, user_input: dict[str, Any]) -> dict[str, str]:
        self._username = user_input[CONF_USERNAME].strip()
        try:
            self._account = await sign_in(
                async_get_clientsession(self.hass),
                self._username,
                user_input[CONF_PASSWORD],
            )
        except AccountLockedError:
            return {"base": "account_locked"}
        except MowerAuthError:
            return {"base": "invalid_auth"}
        except MowerConnectionError:
            _LOGGER.warning("Signing in to the MOWAP cloud failed", exc_info=True)
            return {"base": "cloud_unreachable"}
        return {}

    async def _check(self, data: dict[str, Any]) -> dict[str, str]:
        """Read from the mower. Sets the unique ID if the mower reports its MAC."""
        client = create_client(data)
        cloud = CONF_ALIAS in data
        try:
            async with client:
                await client.update()
        except MowerAuthError:
            return {"base": "cloud_refused"}
        except MowerOfflineError:
            return {"base": "mower_offline"}
        except MowerConnectionError as err:
            _LOGGER.debug("Check failed: %s", err)
            return {"base": "cloud_unreachable" if cloud else "cannot_connect"}
        except MowerTimeoutError:
            return {"base": "cloud_no_reply" if cloud else "no_reply"}
        if client.mac and not cloud:
            await self.async_set_unique_id(format_mac(client.mac.hex()))
        return {}


class MowerOptionsFlow(OptionsFlowWithReload):
    """Asks for the model and what the schedule should know about rain."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Choose the model and the entities."""
        entry = self.config_entry
        if user_input is not None:
            if host := user_input.pop(CONF_LOCAL_HOST, "").strip():
                user_input[CONF_LOCAL_HOST] = host
            # A name the user gave the mower stays.
            if entry.title == entry_title(entry.options):
                self.hass.config_entries.async_update_entry(
                    entry, title=entry_title(user_input)
                )
            return self.async_create_entry(data=user_input)
        return self.async_show_form(
            step_id="init",
            data_schema=self.add_suggested_values_to_schema(
                CLOUD_OPTIONS_SCHEMA if uses_cloud(entry) else OPTIONS_SCHEMA,
                entry.options,
            ),
        )
