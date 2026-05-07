"""Connect to an Envertech WiFi datalogger (TCP server on :14889) and decode frames.

Frame format observed on this unit (firmware V3.01.20):

  68 00 LL 68 TT TT  <14-byte header incl. datalogger MID>  <N x 32-byte module record>  <2-byte trailer>

  start marker      : 0x68 0x00
  length byte (LL)  : 0x20 (32) for heartbeat, 0x56 (86) for data
  marker            : 0x68
  type bytes (TT TT): 10 06 = heartbeat, 10 04 = production data

Per-module 32-byte record (byte offsets within the record):
   0..3   module serial (e.g. 30 57 43 16)
   4..5   constant 7f 79 (firmware/protocol tag)
   6..7   DC voltage         = u16_be / 512          [V]
   8..9   AC power           = u16_be / 64           [W]
  10..13  total energy       = u32_be / 8192         [kWh]
  14..15  unknown (per-module, slowly changing — temperature candidate)
  16..17  AC voltage         = u16_be / 64           [V]
  18..19  AC frequency       = u16_be / 256          [Hz]
  20      unknown (per-module byte; differs strongly even at equal temp)
  21..23  unknown frame-shared 3-byte value
  24..31  zero in observed frames
"""

import socket, struct, sys, time, datetime

HOST, PORT = "192.168.178.34", 14889
LISTEN_S = 360

def is_data_frame(buf: bytes) -> bool:
    return len(buf) >= 6 and buf[:2] == b"\x68\x00" and buf[3] == 0x68 and buf[4:6] == b"\x10\x04"

def split_frames(buf: bytes):
    """Yield complete frames found in buf, returning (frames, leftover)."""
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

def decode_module(rec: bytes):
    return dict(
        serial=rec[0:4].hex(),
        dc_v=struct.unpack(">H", rec[6:8])[0] / 512,
        power_w=struct.unpack(">H", rec[8:10])[0] / 64,
        energy_kwh=struct.unpack(">I", rec[10:14])[0] / 8192,
        ac_v=struct.unpack(">H", rec[16:18])[0] / 64,
        freq_hz=struct.unpack(">H", rec[18:20])[0] / 256,
    )

def decode_frame(frame: bytes):
    if not is_data_frame(frame):
        return None
    datalogger_mid = frame[6:10].hex()
    modules_blob = frame[20:]  # 6 framing + 14 header
    n = len(modules_blob) // 32
    modules = [decode_module(modules_blob[i*32:(i+1)*32]) for i in range(n)]
    return dict(datalogger_mid=datalogger_mid, modules=modules)

def main():
    ts = lambda: f"{datetime.datetime.now():%H:%M:%S}"
    print(f"[{ts()}] connecting to {HOST}:{PORT} ...")
    s = socket.create_connection((HOST, PORT), timeout=10)
    s.settimeout(LISTEN_S)
    print(f"[{ts()}] connected, listening for {LISTEN_S}s")
    buf = b""
    deadline = time.time() + LISTEN_S
    while time.time() < deadline:
        try:
            chunk = s.recv(4096)
        except socket.timeout:
            break
        if not chunk:
            print("connection closed by peer"); break
        buf += chunk
        frames, buf = split_frames(buf)
        for f in frames:
            kind = "DATA" if is_data_frame(f) else "HBEAT" if (len(f) >= 6 and f[4:6] == b"\x10\x06") else "?"
            print(f"\n[{ts()}] {kind} frame ({len(f)}B): {f.hex()}")
            d = decode_frame(f)
            if d:
                print(f"  datalogger MID : {d['datalogger_mid']}")
                for i, m in enumerate(d["modules"], 1):
                    print(f"  module {i}: serial={m['serial']}  "
                          f"P={m['power_w']:6.1f} W  "
                          f"Etot={m['energy_kwh']:7.2f} kWh  "
                          f"Vdc={m['dc_v']:5.1f} V  "
                          f"Vac={m['ac_v']:5.1f} V  "
                          f"f={m['freq_hz']:5.2f} Hz")
    s.close()

if __name__ == "__main__":
    main()
