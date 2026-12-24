# ZHIYUN Molus B300 for Home Assistant

Custom integration `molus_b300` for controlling a **ZHIYUN Molus B300** (PLB106, BLE name `B106_...`) COB light directly from Home Assistant over Bluetooth LE. Home Assistant talks to the light itself, so the **ZY Vega** phone app is not needed and is not used.

> **Unofficial community integration.** This project is not affiliated with, endorsed by, or supported by ZHIYUN (Zhiyun). It is not an official Home Assistant integration. ZHIYUN and the ZHIYUN logo are trademarks of their owner; the logo in `brand/` is used only to identify the compatible product.

## Features

Entity: `light.molus_b300` (the object id follows the name you enter during setup).

| Control | Details |
| --- | --- |
| Power | On / off |
| Brightness | 0–100 % (HA brightness 0–255) |
| Color temperature | 2700–6500 K |

- Uses Home Assistant's Bluetooth integration and `bleak-retry-connector`, so it works with a local Bluetooth adapter or an ESPHome Bluetooth proxy (`active: true`).
- Connects over BLE GATT service `0xFEE9` and keeps the connection; reconnects every 5 seconds if the link drops.
- Reads power, brightness and color temperature from the light, including changes made on the light itself.
- Registers a device (manufacturer ZHIYUN, model B300 Molus) so the light can be placed in an area.
- State is pushed from the light's notifications; no polling.

## Installation

### Manual

1. Copy the folder `custom_components/molus_b300` into your Home Assistant configuration directory, next to `configuration.yaml`.
2. Restart Home Assistant.
3. Make sure Home Assistant can see the light over Bluetooth (local adapter or ESPHome Bluetooth proxy).
4. Close ZY Vega (or any other app) that is connected to the light. The light accepts only one BLE connection at a time; while the phone holds it, Home Assistant cannot connect.
5. Go to **Settings → Devices & services → Add integration**, search for **ZHIYUN Molus B300**.
6. Enter a name and the Bluetooth address (MAC) of the light. You can find the address in the Bluetooth advertisement or with any BLE scanner app.

### HACS (custom repository)

1. In HACS, open **Custom repositories**, add this repository URL with category **Integration**.
2. Install **ZHIYUN Molus B300** and restart Home Assistant.
3. Continue with steps 3–6 above.

## Protocol notes

- Frames: `24 3C | length LE | direction | sequence LE | command LE | payload | CRC-16/XMODEM LE`.
- Commands: power `0x1008`, brightness `0x1001` (float32 percent), color temperature `0x1002` (uint16 kelvin).
- Control commands are sent to the individual device id `0x8001`. The group id `0x8000` is acknowledged by the light but does not change its output.
- The light rounds reported color temperature down to 100 K steps; the entity shows the value reported by the light.

## Limitations

- Only the Molus B300 is supported.
- Only one BLE client can be connected to the light at a time.

## License

MIT. See [LICENSE](LICENSE). The MIT license covers the code in this repository; it does not grant any rights to ZHIYUN trademarks or logos.
