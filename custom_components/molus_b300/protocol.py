"""ZY Vega BLE framing for the Molus B300.

Frame:
  24 3C | length LE | direction | sequence LE | command LE | payload | CRC LE

length is the number of bytes from direction through payload, CRC excluded.
CRC-16/XMODEM (poly 0x1021, init 0x0000) covers those same bytes.
Request direction is 00 01, response direction is 01 00.

Payload starts with the target id as uint16 LE, then an operation byte:
  00 = read, 01 = set.
Individual B300 id is 0x8001, encoded 01 80.
Group id is 0x8000, encoded 00 80. Do not send control writes to 0x8000.
"""

from __future__ import annotations

import struct

from .const import DEVICE_ID, GROUP_ID

MAGIC = b"\x24\x3c"
DIR_REQUEST = b"\x00\x01"
DIR_RESPONSE = b"\x01\x00"


def crc16_xmodem(data: bytes) -> int:
    crc = 0
    for byte in data:
        crc ^= byte << 8
        for _ in range(8):
            if crc & 0x8000:
                crc = ((crc << 1) ^ 0x1021) & 0xFFFF
            else:
                crc = (crc << 1) & 0xFFFF
    return crc


def build_frame(sequence: int, command: int, payload: bytes) -> bytes:
    body = DIR_REQUEST + struct.pack("<HH", sequence & 0xFFFF, command) + payload
    crc = crc16_xmodem(body)
    return MAGIC + struct.pack("<H", len(body)) + body + struct.pack("<H", crc)


def parse_frame(data: bytes) -> dict | None:
    if len(data) < 12 or data[:2] != MAGIC:
        return None
    length = struct.unpack_from("<H", data, 2)[0]
    end = 4 + length
    if len(data) < end + 2:
        return None
    body = data[4:end]
    crc = struct.unpack_from("<H", data, end)[0]
    if crc16_xmodem(body) != crc:
        return None
    direction = body[:2]
    sequence, command = struct.unpack_from("<HH", body, 2)
    payload = body[6:]
    return {
        "direction": direction,
        "sequence": sequence,
        "command": command,
        "payload": payload,
    }


def _target(device_id: int, op: int) -> bytes:
    if device_id == GROUP_ID:
        raise ValueError("group address 0x8000 is acknowledged but not applied")
    return struct.pack("<HB", device_id, op)


def payload_power(on: bool, device_id: int = DEVICE_ID) -> bytes:
    return _target(device_id, 1) + bytes([1 if on else 0])


def payload_power_read(device_id: int = DEVICE_ID) -> bytes:
    return _target(device_id, 0) + b"\x00"


def payload_brightness(percent: float, device_id: int = DEVICE_ID) -> bytes:
    percent = max(0.0, min(100.0, float(percent)))
    return _target(device_id, 1) + struct.pack("<f", percent)


def payload_brightness_read(device_id: int = DEVICE_ID) -> bytes:
    return _target(device_id, 0) + b"\x00\x00\x00\x00"


def payload_cct(kelvin: int, device_id: int = DEVICE_ID) -> bytes:
    return _target(device_id, 1) + struct.pack("<H", int(kelvin))


def payload_cct_read(device_id: int = DEVICE_ID) -> bytes:
    return _target(device_id, 0) + b"\x00\x00"


def decode_payload(command: int, payload: bytes) -> dict:
    """Decode a response payload. Values follow the 3-byte prefix id+op."""
    out: dict = {}
    if len(payload) < 3:
        return out
    device_id = struct.unpack_from("<H", payload, 0)[0]
    out["device_id"] = device_id
    out["op"] = payload[2]
    rest = payload[3:]
    if command == 0x1008 and len(rest) >= 1:
        out["on"] = rest[0] == 1
    elif command == 0x1001 and len(rest) >= 4:
        out["brightness_pct"] = struct.unpack_from("<f", rest, 0)[0]
    elif command == 0x1002 and len(rest) >= 2:
        out["kelvin"] = struct.unpack_from("<H", rest, 0)[0]
    return out
