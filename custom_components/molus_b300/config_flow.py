"""Config flow for the Molus B300."""

from __future__ import annotations

import re
from typing import Any

import voluptuous as vol

from homeassistant.components.bluetooth import (
    BluetoothServiceInfoBleak,
    async_discovered_service_info,
)
from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.const import CONF_NAME

from .const import CONF_MAC, DEFAULT_NAME, DOMAIN, LOCAL_NAME_PREFIX

MAC_RE = re.compile(r"^([0-9A-F]{2}:){5}[0-9A-F]{2}$")
MAC_PLAIN_RE = re.compile(r"^[0-9A-F]{12}$")


def normalize_mac(value: str) -> str:
    """Return an upper-case colon separated address.

    Accepts ``aa:bb:cc:dd:ee:ff``, ``AA-BB-CC-DD-EE-FF`` and ``AABBCCDDEEFF``.
    """
    raw = value.strip().upper().replace("-", ":")
    if MAC_PLAIN_RE.match(raw):
        raw = ":".join(raw[i : i + 2] for i in range(0, 12, 2))
    return raw


def _is_molus_b300(info: BluetoothServiceInfoBleak) -> bool:
    name = info.name or ""
    local_name = getattr(info.advertisement, "local_name", None) or ""
    return name.startswith(LOCAL_NAME_PREFIX) or local_name.startswith(
        LOCAL_NAME_PREFIX
    )


class MolusB300ConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle setup of one or more Molus B300 lights, one entry per address."""

    VERSION = 1

    def __init__(self) -> None:
        self._discovery_info: BluetoothServiceInfoBleak | None = None
        self._discovered: dict[str, BluetoothServiceInfoBleak] = {}

    def _abort_other_flows_in_progress(self, unique_id: str) -> None:
        """Close a pending discovery flow for the same light.

        A discovered light waits for confirmation in its own flow. If the user
        adds that light from the setup dialog instead, that pending flow must
        not block it with "already in progress".
        """
        for progress in self._async_in_progress(
            include_uninitialized=True, match_context={"unique_id": unique_id}
        ):
            if progress["flow_id"] != self.flow_id:
                self.hass.config_entries.flow.async_abort(progress["flow_id"])

    # --- automatic Bluetooth discovery -------------------------------------

    async def async_step_bluetooth(
        self, discovery_info: BluetoothServiceInfoBleak
    ) -> ConfigFlowResult:
        """Handle a Molus B300 found by any Home Assistant Bluetooth scanner."""
        await self.async_set_unique_id(discovery_info.address.upper())
        self._abort_if_unique_id_configured()
        self._discovery_info = discovery_info
        self.context["title_placeholders"] = {
            "name": discovery_info.name or DEFAULT_NAME
        }
        return await self.async_step_bluetooth_confirm()

    async def async_step_bluetooth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask the user to confirm adding the discovered light."""
        assert self._discovery_info is not None
        info = self._discovery_info
        address = info.address.upper()
        if user_input is not None:
            name = str(user_input.get(CONF_NAME, "")).strip() or DEFAULT_NAME
            return self.async_create_entry(
                title=name,
                data={CONF_NAME: name, CONF_MAC: address},
            )
        self._set_confirm_only()
        return self.async_show_form(
            step_id="bluetooth_confirm",
            description_placeholders={
                "name": info.name or DEFAULT_NAME,
                "address": address,
            },
            data_schema=vol.Schema(
                {vol.Optional(CONF_NAME, default=DEFAULT_NAME): str}
            ),
        )

    # --- manual setup -------------------------------------------------------

    def _collect_discovered(self) -> None:
        """Remember connectable, not yet configured Molus B300 advertisements."""
        configured = self._async_current_ids(include_ignore=False)
        for info in async_discovered_service_info(self.hass, connectable=True):
            address = info.address.upper()
            if address in configured or address in self._discovered:
                continue
            if _is_molus_b300(info):
                self._discovered[address] = info

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Offer discovered lights, otherwise go straight to manual entry."""
        self._collect_discovered()
        if self._discovered:
            return self.async_show_menu(
                step_id="user",
                menu_options=["discovery", "manual"],
            )
        return await self.async_step_manual()

    async def async_step_discovery(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Let the user pick one of the lights Home Assistant has discovered."""
        if not self._discovered:
            self._collect_discovered()
        if not self._discovered:
            return await self.async_step_manual()

        if user_input is not None:
            address = str(user_input[CONF_MAC]).upper()
            name = str(user_input.get(CONF_NAME, "")).strip() or DEFAULT_NAME
            self._abort_other_flows_in_progress(address)
            await self.async_set_unique_id(address)
            self._abort_if_unique_id_configured()
            return self.async_create_entry(
                title=name,
                data={CONF_NAME: name, CONF_MAC: address},
            )

        options = {
            address: f"{info.name or DEFAULT_NAME} ({address})"
            for address, info in self._discovered.items()
        }
        return self.async_show_form(
            step_id="discovery",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_MAC): vol.In(options),
                    vol.Optional(CONF_NAME, default=DEFAULT_NAME): str,
                }
            ),
        )

    async def async_step_manual(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Add a light by typing its Bluetooth address."""
        errors: dict[str, str] = {}
        name = DEFAULT_NAME
        mac = ""
        if user_input is not None:
            mac = normalize_mac(str(user_input.get(CONF_MAC, "")))
            name = str(user_input.get(CONF_NAME, "")).strip() or DEFAULT_NAME
            if not MAC_RE.match(mac):
                errors[CONF_MAC] = "invalid_mac"
            else:
                self._abort_other_flows_in_progress(mac)
                await self.async_set_unique_id(mac)
                self._abort_if_unique_id_configured()
                return self.async_create_entry(
                    title=name,
                    data={CONF_NAME: name, CONF_MAC: mac},
                )

        schema = vol.Schema(
            {
                vol.Required(CONF_NAME, default=name): str,
                vol.Required(CONF_MAC, description={"suggested_value": mac}): str,
            }
        )
        return self.async_show_form(
            step_id="manual", data_schema=schema, errors=errors
        )
