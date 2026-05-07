"""Frame decoder for Envertech Wi-Fi datalogger TCP stream.

See README_DATA.md for the full reverse-engineered protocol description.

Per-module 32-byte record (offsets within the record):
   0..3   module serial
   4..5   firmware/protocol tag (constant 7f 79)
   6..7   DC voltage     = u16_be / 512   [V]
   8..9   AC power       = u16_be / 64    [W]
  10..13  lifetime energy= u32_be / 8192  [kWh]
  14..15  unknown (likely temperature, divisor not yet known)
  16..17  AC voltage     = u16_be / 64    [V]
  18..19  AC frequency   = u16_be / 256   [Hz]
  20..31  unknown / reserved
"""

import struct

START = b"\x68\x00"
MARKER = 0x68
TYPE_DATA = b"\x10\x04"
TYPE_HEARTBEAT = b"\x10\x06"


def is_data_frame(buf: bytes) -> bool:
    return (
        len(buf) >= 6
        and buf[:2] == START
        and buf[3] == MARKER
        and buf[4:6] == TYPE_DATA
    )


def split_frames(buf: bytes):
    """Pull complete frames out of a buffer; returns (frames, leftover)."""
    frames, i = [], 0
    while i + 4 <= len(buf):
        if buf[i] == 0x68 and buf[i + 1] == 0x00 and buf[i + 3] == 0x68:
            ln = buf[i + 2]
            end = i + ln
            if end > len(buf):
                break
            frames.append(buf[i:end])
            i = end
        else:
            i += 1
    return frames, buf[i:]


def decode_module(rec: bytes) -> dict:
    return {
        "serial": rec[0:4].hex(),
        "dc_v": struct.unpack(">H", rec[6:8])[0] / 512,
        "power_w": struct.unpack(">H", rec[8:10])[0] / 64,
        "energy_kwh": struct.unpack(">I", rec[10:14])[0] / 8192,
        "ac_v": struct.unpack(">H", rec[16:18])[0] / 64,
        "freq_hz": struct.unpack(">H", rec[18:20])[0] / 256,
    }


def decode_frame(frame: bytes) -> dict | None:
    if not is_data_frame(frame):
        return None
    datalogger_mid = frame[6:10].hex()
    # 6 bytes of framing + 14 bytes of header = 20; trailing 2 bytes are
    # the (unverified) checksum, which integer division naturally drops.
    modules_blob = frame[20:]
    n = len(modules_blob) // 32
    modules = [decode_module(modules_blob[i * 32:(i + 1) * 32]) for i in range(n)]
    return {"datalogger_mid": datalogger_mid, "modules": modules}
