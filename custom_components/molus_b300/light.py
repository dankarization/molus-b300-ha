"""Light platform for the ZHIYUN Molus B300."""

from __future__ import annotations

import asyncio
import logging
from typing import TYPE_CHECKING, Any

from bleak.backends.characteristic import BleakGATTCharacteristic
from bleak_retry_connector import BleakClientWithServiceCache, establish_connection

from homeassistant.components.bluetooth import async_ble_device_from_address
from homeassistant.components.light import (
    ATTR_BRIGHTNESS,
    ATTR_COLOR_TEMP_KELVIN,
    ColorMode,
    LightEntity,
)

ATTR_COLOR_TEMP = "color_temp"  # mireds, older Home Assistant
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_NAME
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import CONNECTION_BLUETOOTH, DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback

if TYPE_CHECKING:
    from bleak.backends.device import BLEDevice

from .const import (
    DOMAIN,
    CMD_BRIGHTNESS,
    CMD_CCT,
    CMD_POWER,
    COMMAND_TIMEOUT,
    CONF_MAC,
    DEVICE_ID,
    MAX_KELVIN,
    MIN_KELVIN,
    NOTIFY_UUID,
    RECONNECT_DELAY,
    WRITE_UUID,
)
from .protocol import (
    build_frame,
    decode_payload,
    parse_frame,
    payload_brightness,
    payload_brightness_read,
    payload_cct,
    payload_cct_read,
    payload_power,
    payload_power_read,
)

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    async_add_entities(
        [MolusB300Light(hass, entry.data[CONF_NAME], entry.data[CONF_MAC])]
    )


class MolusB300Light(LightEntity):
    _attr_supported_color_modes = {ColorMode.COLOR_TEMP}
    _attr_color_mode = ColorMode.COLOR_TEMP
    _attr_min_color_temp_kelvin = MIN_KELVIN
    _attr_max_color_temp_kelvin = MAX_KELVIN
    _attr_should_poll = False

    def __init__(self, hass: HomeAssistant, name: str, mac: str) -> None:
        self.hass = hass
        self._attr_name = name
        self._attr_icon = "mdi:lightbulb"
        self._mac = mac.upper()
        self._attr_unique_id = self._mac
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, self._mac)},
            connections={(CONNECTION_BLUETOOTH, self._mac)},
            manufacturer="ZHIYUN",
            model="B300 Molus",
            name=name,
            sw_version="1.7.4",
        )
        self._client: BleakClientWithServiceCache | None = None
        self._seq = 1
        self._lock = asyncio.Lock()
        self._pending: dict[int, asyncio.Future] = {}
        self._reconnect_task: asyncio.Task | None = None
        self._closing = False
        self._attr_is_on = None
        self._attr_brightness = None
        self._attr_color_temp_kelvin = None
        self._attr_available = False

    async def async_added_to_hass(self) -> None:
        self._reconnect_task = self.hass.async_create_background_task(
            self._connection_loop(), f"molus_b300_{self._mac}"
        )

    async def async_will_remove_from_hass(self) -> None:
        self._closing = True
        if self._reconnect_task:
            self._reconnect_task.cancel()
        await self._disconnect()

    async def _connection_loop(self) -> None:
        while not self._closing:
            try:
                if self._client is None or not self._client.is_connected:
                    await self._connect()
            except asyncio.CancelledError:
                raise
            except Exception as err:  # noqa: BLE001
                _LOGGER.debug("Molus B300 %s connect failed: %s", self._mac, err)
                self._attr_available = False
                self.async_write_ha_state()
            await asyncio.sleep(RECONNECT_DELAY)

    def _async_ble_device(self) -> BLEDevice | None:
        """Return the light from whichever connectable scanner HA picks now."""
        return async_ble_device_from_address(self.hass, self._mac, connectable=True)

    async def _connect(self) -> None:
        device = self._async_ble_device()
        if device is None:
            raise RuntimeError(f"Bluetooth device {self._mac} not found")
        # Ask Home Assistant's Bluetooth manager for a fresh BLEDevice on every
        # retry. It returns the device as seen by the connectable adapter or
        # ESPHome Bluetooth proxy with the best signal, so a reconnect can go
        # through a different adapter or proxy than the previous connection.
        client = await establish_connection(
            BleakClientWithServiceCache,
            device,
            self._mac,
            disconnected_callback=self._on_disconnect,
            ble_device_callback=self._async_ble_device,
        )
        await client.start_notify(NOTIFY_UUID, self._on_notify)
        self._client = client
        self._attr_available = True
        # Always address the individual device id 0x8001 after a reconnect.
        # The group id 0x8000 is answered but the light keeps the old value.
        await self._refresh()
        self.async_write_ha_state()

    def _on_disconnect(self, _client: BleakClientWithServiceCache) -> None:
        self._client = None
        self._attr_available = False
        self.hass.loop.call_soon_threadsafe(self.async_write_ha_state)

    async def _disconnect(self) -> None:
        client = self._client
        self._client = None
        if client is not None:
            try:
                await client.disconnect()
            except Exception:  # noqa: BLE001
                pass

    def _on_notify(self, _char: BleakGATTCharacteristic, data: bytearray) -> None:
        frame = parse_frame(bytes(data))
        if frame is None:
            return
        decoded = decode_payload(frame["command"], frame["payload"])
        if decoded.get("device_id") not in (None, DEVICE_ID):
            return
        if "on" in decoded:
            self._attr_is_on = decoded["on"]
        if "brightness_pct" in decoded:
            pct = max(0.0, min(100.0, float(decoded["brightness_pct"])))
            self._attr_brightness = round(pct / 100.0 * 255)
        if "kelvin" in decoded:
            kelvin = int(decoded["kelvin"])
            if MIN_KELVIN <= kelvin <= MAX_KELVIN:
                self._attr_color_temp_kelvin = kelvin
        fut = self._pending.pop(frame["sequence"], None)
        if fut is not None and not fut.done():
            fut.set_result(decoded)
        self.hass.loop.call_soon_threadsafe(self.async_write_ha_state)

    async def _send(self, command: int, payload: bytes) -> dict | None:
        async with self._lock:
            client = self._client
            if client is None or not client.is_connected:
                raise RuntimeError("Molus B300 is not connected")
            seq = self._seq
            self._seq = (self._seq + 1) & 0xFFFF
            frame = build_frame(seq, command, payload)
            fut: asyncio.Future = self.hass.loop.create_future()
            self._pending[seq] = fut
            await client.write_gatt_char(WRITE_UUID, frame, response=False)
            try:
                return await asyncio.wait_for(fut, COMMAND_TIMEOUT)
            except TimeoutError:
                self._pending.pop(seq, None)
                _LOGGER.debug("Molus B300 %s timed out on command 0x%04x", self._mac, command)
                return None

    async def _refresh(self) -> None:
        await self._send(CMD_POWER, payload_power_read(DEVICE_ID))
        await self._send(CMD_BRIGHTNESS, payload_brightness_read(DEVICE_ID))
        await self._send(CMD_CCT, payload_cct_read(DEVICE_ID))

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self._send(CMD_POWER, payload_power(True, DEVICE_ID))
        if ATTR_BRIGHTNESS in kwargs:
            percent = kwargs[ATTR_BRIGHTNESS] / 255.0 * 100.0
            await self._send(CMD_BRIGHTNESS, payload_brightness(percent, DEVICE_ID))
        kelvin = None
        if ATTR_COLOR_TEMP_KELVIN in kwargs:
            kelvin = int(kwargs[ATTR_COLOR_TEMP_KELVIN])
        elif ATTR_COLOR_TEMP in kwargs and kwargs[ATTR_COLOR_TEMP]:
            kelvin = round(1_000_000 / int(kwargs[ATTR_COLOR_TEMP]))
        if kelvin is not None:
            kelvin = max(MIN_KELVIN, min(MAX_KELVIN, kelvin))
            await self._send(CMD_CCT, payload_cct(kelvin, DEVICE_ID))
        self._attr_is_on = True
        self.async_write_ha_state()

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self._send(CMD_POWER, payload_power(False, DEVICE_ID))
        self._attr_is_on = False
        self.async_write_ha_state()
