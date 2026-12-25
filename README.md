# ZHIYUN Molus B300 for Home Assistant

Custom integration `molus_b300` for controlling a **ZHIYUN Molus B300** (PLB106, BLE name `B106_...`) COB light directly from Home Assistant over Bluetooth LE. Home Assistant talks to the light itself, so the **ZY Vega** phone app is not needed and is not used.

> **Unofficial community integration.** This project is not affiliated with, endorsed by, or supported by ZHIYUN (Zhiyun). It is not an official Home Assistant integration. ZHIYUN and the ZHIYUN logo are trademarks of their owner; the logo in `brand/` is used only to identify the compatible product.

![Molus B300 integration in Home Assistant](images/integration.png)

## Features

- Entity: a `light` entity per light (the object id follows the name you enter during setup).
- **Manual setup:** type the Bluetooth address (MAC) of any Molus B300.
- **Bluetooth discovery:** Home Assistant offers a discovered Molus B300 for confirmation, and the setup dialog lists lights it can currently see.
- **Multiple lights:** add each Molus B300 as its own entry; one entry per address.
- **All Bluetooth adapters and proxies:** connections go through Home Assistant's shared Bluetooth stack, which uses every local adapter (USB, built-in) and every ESPHome Bluetooth proxy that can reach the light.

| Control | Details |
| --- | --- |
| Power | On / off |
| Brightness | 0–100 % (HA brightness 0–255) |
| Color temperature | 2700–6500 K |

- Connects over BLE GATT service `0xFEE9` and keeps the connection; reconnects every 5 seconds if the link drops.
- Reads power, brightness and color temperature from the light, including changes made on the light itself.
- Registers a device (manufacturer ZHIYUN, model B300 Molus) so the light can be placed in an area.
- State is pushed from the light's notifications; no polling.

## Requirements

- Home Assistant with the **Bluetooth** integration set up: a local Bluetooth adapter, one or more ESPHome **Bluetooth proxies** with `active: true`, or both.
- The light must be reachable by at least one connectable adapter or proxy.

## Installation

### Manual

1. Copy the folder `custom_components/molus_b300` into your Home Assistant configuration directory, next to `configuration.yaml`.
2. Restart Home Assistant.
3. Close ZY Vega (or any other app) that is connected to the light. The light accepts only one BLE connection at a time; while the phone holds it, Home Assistant cannot connect.
4. Add the light as described in **Setup** below.

### HACS (custom repository)

1. In HACS, open **Custom repositories**, add this repository URL with category **Integration**.
2. Install **ZHIYUN Molus B300** and restart Home Assistant.
3. Continue with step 3 above.

## Setup

### Automatic discovery

When Home Assistant sees a Molus B300 (Bluetooth name starting with `B106_`) through any of its adapters or proxies, it shows **ZHIYUN Molus B300** under **Settings → Devices & services → Discovered**. Click **Add**, confirm, and optionally change the name.

The light stops advertising while something is connected to it. If it does not show up, disconnect ZY Vega or any other client and wait a few seconds.

### Manual

1. Go to **Settings → Devices & services → Add integration**, search for **ZHIYUN Molus B300**.
2. If Home Assistant currently sees unconfigured Molus B300 lights, choose **Add a discovered Molus B300** and pick one, or choose **Enter a Bluetooth address manually**.
3. For manual entry, type a name and the Bluetooth address of the light, for example `AA:BB:CC:DD:EE:FF`. Dashes or no separators are accepted too. You can find the address in a BLE scanner app or in the Bluetooth advertisement.
4. To add another Molus B300, repeat with its own address.

An existing entry from version 0.1 keeps working: entries are identified by the light's address.

## Bluetooth adapters and proxies

The integration does not open its own Bluetooth scanner and is not bound to a specific adapter or proxy. On every connection attempt, and on every retry inside `bleak-retry-connector`, it asks the Home Assistant Bluetooth manager for the light by address (`async_ble_device_from_address(..., connectable=True)`). Home Assistant answers with the connectable local adapter or ESPHome Bluetooth proxy that currently has the best route to the light. If that adapter or proxy goes away, the next reconnect uses whichever suitable scanner still sees the light.

## Protocol notes

- Frames: `24 3C | length LE | direction | sequence LE | command LE | payload | CRC-16/XMODEM LE`.
- Commands: power `0x1008`, brightness `0x1001` (float32 percent), color temperature `0x1002` (uint16 kelvin).
- Control commands are sent to the individual device id `0x8001`. The group id `0x8000` is acknowledged by the light but does not change its output.
- The light rounds reported color temperature down to 100 K steps; the entity shows the value reported by the light.
- Advertisement: the primary advertisement carries flags and Bluetooth Mesh Proxy service data (`0x1828`); the name `B106_XXXX` and manufacturer data come in the scan response. Discovery therefore matches the name prefix `B106_`.

## Limitations

- Only the Molus B300 is supported.
- Only one BLE client can be connected to the light at a time.

## Changelog

### 0.2.0

- Manual setup accepts any Bluetooth address; no address is prefilled.
- Bluetooth discovery: discovered Molus B300 lights are offered for confirmation, and the setup dialog can list discovered lights.
- More than one Molus B300 can be added.
- Connections and reconnects use any connectable Home Assistant Bluetooth adapter or ESPHome Bluetooth proxy.

### 0.1.0

- First version: power, brightness and color temperature over BLE.

## License

MIT. See [LICENSE](LICENSE). The MIT license covers the code in this repository; it does not grant any rights to ZHIYUN trademarks or logos.
