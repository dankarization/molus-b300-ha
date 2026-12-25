"""Constants for the ZHIYUN Molus B300 integration."""

DOMAIN = "molus_b300"

CONF_MAC = "mac"

DEFAULT_NAME = "Molus B300"

# The Molus B300 (PLB106) advertises as "B106_XXXX". The name is carried in the
# scan response together with manufacturer data (company 0x0905, "pl0106").
LOCAL_NAME_PREFIX = "B106_"

SERVICE_UUID = "0000fee9-0000-1000-8000-00805f9b34fb"
WRITE_UUID = "d44bc439-abfd-45a2-b575-925416129600"
NOTIFY_UUID = "d44bc439-abfd-45a2-b575-925416129601"

# Individual device id seen in ZY Vega. 0x8000 is the group address and
# is acknowledged without applying the new value.
DEVICE_ID = 0x8001
GROUP_ID = 0x8000

CMD_BRIGHTNESS = 0x1001
CMD_CCT = 0x1002
CMD_POWER = 0x1008

MIN_KELVIN = 2700
MAX_KELVIN = 6500

RECONNECT_DELAY = 5
COMMAND_TIMEOUT = 2.0
