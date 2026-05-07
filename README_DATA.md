# Envertech Microinverter Reader

Reverse-engineered notes and a working decoder for reading live production data
from an Envertech Wi-Fi datalogger over the local network, with no cloud
dependency and no inverter reconfiguration.

The reference deployment used to derive this is one Envertech micro-inverter
(2 modules) on a home network in `192.168.178.0/24`, datalogger MID `30574316`,
firmware `V3.01.20 (2024-03-28 10:00 2M)`. The protocol details below should
hold for any Envertech datalogger built on the same Hi-Flying Wi-Fi module
family (HF-LPB100 / HF-A21 series, OUI `40:2A:8F`).

## Hardware Identification

The Wi-Fi datalogger built into Envertech inverters is an OEM module from
Shanghai High-Flying Electronics (Hi-Flying). On the LAN it shows up as an
ordinary DHCP client with these fingerprints:

- MAC OUI `40:2A:8F` (Shanghai High-Flying Electronics)
- HTTP port 80 returns `Server: HTTPD` and `WWW-Authenticate: Basic realm="USER LOGIN"`
- TCP port 14889 open (the transparent serial-over-TCP bridge)
- Default Wi-Fi AP SSID equals the datalogger MID (e.g. `30574316`) when in AP/AP+STA mode

## Discovery on the LAN

The datalogger does not advertise itself via mDNS/SSDP. Discovery boils down
to a sweep of the subnet plus MAC vendor and port fingerprinting.

A typical workflow on macOS/Linux:

```sh
# 1. Populate the ARP cache by pinging the whole /24
for i in $(seq 1 254); do (ping -c1 -W200 192.168.178.$i >/dev/null 2>&1 &); done
sleep 4
arp -a -n | grep -v incomplete

# 2. Look for OUI 40:2a:8f (Hi-Flying); confirm with a port probe
nmap -sT -Pn -p 80,14889 --open <candidate-ip>

# 3. Confirm by hitting the admin page (default creds admin/admin)
curl -su admin:admin http://<candidate-ip>/ | head
# A real Envertech datalogger returns a Chinese-titled HTML page
# with id="child_page" iframe and getUrl() menu function.
```

If the inverter has been factory-reset, it falls back to AP-only mode and
serves the admin UI at `10.10.100.254` after you join its open WLAN named
after the MID.

## Admin Web UI

Reachable at `http://<datalogger-ip>/` with HTTP Basic auth.
Default credentials are `admin` / `admin` and are very rarely changed in the
field — the Envertech installation manual does not even mention them.

The landing page is a frame container; the real pages live at fixed
filenames whose final segment is `_en.html` (English) or `_cn.html` (Chinese).
Numeric `v` values from the JS `getUrl()` map to:

- `1` → `status_en.html` — device info, current Wi-Fi state, IPs, RSSI
- `2` → `select_en.html` — Wi-Fi mode (AP / STA / AP+STA)
- `3` → `wireless_en.html` — STA SSID/auth/encryption/passphrase, WAN IP config
- `4` → `wirepoint_en.html` — AP-side SSID/auth, LAN IP config
- `5` → `port_en.html` — UART parameters and the TCP/UDP socket settings
- `6` → `account_en.html` — change admin password
- `7` → `update_en.html` — firmware upload
- `8` → `restart_en.html`
- `9` → `reset_en.html` — factory reset

The values shown in each form are injected as JavaScript `var` assignments
in the served HTML, so they can be scraped without rendering:

```sh
curl -su admin:admin http://192.168.178.34/status_en.html \
  | grep -oE 'var [a-z_]+ *= *"[^"]*"'
```

Useful variables to grep for:

- `cover_mid` — datalogger MID (also the AP SSID)
- `cover_ver` — firmware version string
- `cover_sta_ssid`, `cover_sta_rssi`, `cover_sta_ip` — STA mode status
- `net_setting_pro` (`TCP`/`UDP`), `net_setting_cs` (`SERVER`/`CLIENT`),
  `net_setting_ip`, `net_setting_port` — where the inverter forwards data
- `uart_setting_baud` — serial baud rate to the inverter MCU (default `115200`)

In the reference unit, `port_en.html` reports `TCP / SERVER / port 14889`,
which is why a plain `nc <ip> 14889` from anywhere on the LAN works.

## Two Modes for Getting Data

There are two coexisting paths into the datalogger; both expose the same
underlying serial stream from the inverter:

- Pull mode (TCP server, recommended): the datalogger listens on TCP `14889`.
  Any LAN client that opens a connection receives the inverter's serial bytes
  in real time. No reconfiguration needed.
- Push mode (UDP client): the datalogger can be configured (port_en.html →
  Protocol `UDP`, Server IP set to a collector) to push the same frames as
  UDP datagrams to a collector on port `14889`. This is what the popular
  Node-RED flow `ca5776ad5ea08bde1bb377007de66e11` consumes. Useful if you
  cannot maintain a long-lived TCP connection to the inverter, but it
  conflicts with sending data to the Envertech cloud (only one destination).

The frames on the wire are byte-identical between the two modes.

## Frame Format

The serial stream consists of fixed-marker frames. Two frame types have been
observed; both share the same outer structure:

```
offset  bytes  meaning
  0     0x68   start marker (high byte)
  1     0x00   start marker (low byte)
  2     LL     total frame length in bytes (includes the framing itself)
  3     0x68   marker
  4..5  TT TT  frame type
  6..   ...    payload (length = LL - 6)
```

There is no separate trailer; `LL` is the complete on-wire length. After
`LL` bytes, the next frame starts immediately with another `68 00`.

Two type codes seen so far:

- `10 06` — Heartbeat. `LL = 0x20` (32 bytes total). Sent every ~35 s.
- `10 04` — Production data. `LL = 0x56` (86 bytes total) for a 2-module
  inverter. Sent every ~2 min.

For larger inverters the data frame grows by 32 bytes per additional module
(`LL = 22 + 32 * N`).

### Heartbeat (32 B, type `10 06`)

Example captured byte stream:

```
68 00 20 68 10 06 30 57 43 16 00 00 00 00 00 01 4b 00 00 ab 01 00 00 01 00 00 00 00 00 00 34 16
```

Field breakdown (offsets relative to start of frame):

- `0..5`: framing as above
- `6..9`: datalogger MID (here `30 57 43 16` → MID `30574316`)
- `10..18`: zeros / unknown
- `19`: monotonically increasing counter (here `0xab`, increments by 1 per
  data frame interval)
- `20..29`: a small repeating pattern (`01 00 00 01 00 00 00 00 00 00`),
  meaning unknown
- `30`: counter (here `0x34`, increments slowly — appears to be a minute-ish
  counter)
- `31`: `0x16` (constant in all observed frames)

Heartbeats carry no production data and can be safely skipped by a consumer.

### Production Data (86 B, type `10 04`)

Example captured byte stream (two real frames, ~2 minutes apart, midday May):

```
68 00 56 68 10 04 30 57 43 16 7f a1 79 00 00 00 00 00 00 00 \
30 57 43 16 7f 79 42 ac 07 f0 00 2d 0d 43 23 99 3b d0 31 f6 00 00 00 00 00 00 00 00 00 00 00 00 \
30 57 43 17 7f 79 43 7c 2b be 00 34 99 e1 25 a6 3b d0 31 f6 00 00 00 00 00 00 00 00 00 00 00 00 \
5c 16
```

Outer layout:

- `0..5`: framing (`68 00 56 68 10 04`)
- `6..9`: datalogger MID (`30 57 43 16`)
- `10..19`: 10-byte device-level header. Byte 10 (`0x7f`) and byte 11 (varies
  slightly between frames) appear time-related; bytes 12..19 are zero in all
  observed frames. Decoding not required for production data.
- `20..(20 + 32*N - 1)`: N module records, 32 bytes each
- last 2 bytes: trailer (changes between frames; likely a checksum, not yet
  reverse-engineered — readers do not need it)

Per-module 32-byte record. All multi-byte integers are big-endian.

- `0..3`: module serial (e.g. `30 57 43 16`)
- `4..5`: constant `7f 79` across all observed frames (firmware/protocol tag)
- `6..7`: DC voltage, `u16_be / 512` → volts
- `8..9`: AC power output, `u16_be / 64` → watts
- `10..13`: lifetime energy, `u32_be / 8192` → kWh
- `14..15`: unknown per-module 16-bit value (strongest remaining temperature
  candidate; see Open Questions below)
- `16..17`: AC voltage, `u16_be / 64` → volts
- `18..19`: AC frequency, `u16_be / 256` → Hz
- `20`: unknown per-module byte (varies between modules even when both are
  idle and at the same actual temperature, so it is not a simple temperature
  scale)
- `21..23`: 3-byte value that is identical for every module within the same
  frame (so frame-shared, not per-module). Slowly changing across frames.
- `24..31`: zero in all observed frames

The DC voltage divisor (`/512`) was confirmed against the Envertech cloud
backend's per-module CSV export: at 20:11:20 the captured frame yielded
`12178 / 512 = 23.785 V` (module 1) and `12211 / 512 = 23.853 V` (module 2),
which match the backend's `23.79 V` / `23.85 V` to within rounding. AC
voltage and frequency match the same export to four significant figures with
`/64` and `/256` respectively. Earlier guesses that mapped DC voltage to
bytes 14..15 with a `/256` divisor were wrong; bytes 14..15 are something
else (see below).

Worked example for module 1 of the captured frame above
(`30 57 43 16 7f 79 42 ac 07 f0 00 2d 0d 43 23 99 3b d0 31 f6 ...`):

- bytes 6..7 = `42 ac` = 17068 → Vdc = 17068 / 512 = **33.34 V**
- bytes 8..9 = `07 f0` = 2032 → P = 2032 / 64 = **31.75 W**
- bytes 10..13 = `00 2d 0d 43` = 2952515 → E = 2952515 / 8192 = **360.41 kWh**
- bytes 16..17 = `3b d0` = 15312 → Vac = 15312 / 64 = **239.25 V**
- bytes 18..19 = `31 f6` = 12790 → f = 12790 / 256 = **49.96 Hz**

For module 2 of the same frame, the AC voltage and frequency bytes are
identical to module 1 (`3b d0 31 f6`), as expected — both modules feed the
same grid leg.

## Cadence

Observed in the reference unit at midday with both modules producing:

- Heartbeat (`10 06`): every ~35 seconds
- Data frame (`10 04`): every ~120 seconds

The data interval is set by the inverter MCU, not by the Wi-Fi module, so it
is not configurable through the admin UI. A consumer should expect minutes
between meaningful updates and not poll faster.

The TCP server appears to drop a connected client after ~5–6 minutes of
inactivity from the client side; reconnect on `recv` returning empty.

## Using listen.py

`listen.py` opens a TCP connection to the datalogger, splits the byte
stream into frames using the framing rules above, classifies each frame as
heartbeat or data, and prints decoded module values for data frames.

```sh
python3 listen.py
```

Configuration is at the top of the file (`HOST`, `PORT`, `LISTEN_S`).
No external dependencies. Sample output:

```
[11:47:35] DATA frame (86B): 680056681004305743167fa179...
  datalogger MID : 30574316
  module 1: serial=30574316  P=  31.8 W  Etot= 360.41 kWh  Vdc= 33.3 V  Vac=239.2 V  f=49.96 Hz
  module 2: serial=30574317  P= 175.0 W  Etot= 420.81 kWh  Vdc= 33.7 V  Vac=239.2 V  f=49.96 Hz
```

If the script connects but only sees heartbeats, leave it running for at
least 2–3 minutes — the data frame interval is long.

## Open Questions

The following are known to be present but not yet decoded. None of them are
required for the headline numbers (DC voltage, AC power, energy, AC voltage,
frequency); they are documented here so a future investigator does not need
to start over.

- Module temperature. Confirmed present in the cloud backend's per-module
  CSV export (e.g. 29.50 °C / 29.20 °C for the two modules in the 20:11:20
  frame), so it must be in the wire format somewhere. Process of elimination
  leaves three locations:
  - bytes 14..15 (per-module, slowly changing, moves in the right direction
    relative to the other module — but no clean integer divisor maps the
    captured values to the backend reading; needs a daytime capture with
    larger temperature spread to fit the encoding)
  - byte 20 (per-module, but differs by 72 between two modules whose actual
    temperatures differ by only 0.3 °C, so not a plain Celsius scale —
    possibly a status/state code rather than temperature)
  - bytes 21..23 (frame-shared, so cannot be per-module — but might be a
    device-level ambient reading that happens to also surface in the app)
- Bytes 10..19 of the data frame header (between datalogger MID and the
  first module record). All zeros except bytes 10–11 in observed frames.
- Last 2 bytes of every data frame (`5c 16`, `9b 16`, etc. — the second byte
  is consistently `0x16`). Likely a 16-bit checksum over the preceding
  payload; trial against CRC-16/XMODEM, CRC-16/MODBUS, and a simple sum
  modulo 0x10000 has not been attempted.

## Security Notes

Two issues found while exploring the reference deployment that anyone
running an Envertech datalogger on a shared LAN should be aware of:

- The admin UI accepts the default credentials `admin` / `admin`. There is
  no rate limiting and no HTTPS. Change the password via `account_en.html`.
- `wireless_en.html` echoes the configured Wi-Fi WPA passphrase back in the
  served HTML as a JavaScript string literal (`var sta_setting_wpakey="..."`).
  Combined with the default-credentials issue above, any device on the LAN
  can read the home Wi-Fi password in cleartext over HTTP. There is no
  firmware setting to suppress this. Mitigations: change the admin password
  immediately, ideally place the datalogger on an isolated IoT VLAN, and
  consider rotating the Wi-Fi key if untrusted devices have been on the LAN.

## References

- Node-RED contributed flow that decodes the UDP push variant:
  <https://flows.nodered.org/flow/ca5776ad5ea08bde1bb377007de66e11>
- Hi-Flying HF-LPB100 / HF-A21 datasheet (the OEM Wi-Fi module). The
  admin UI page set (`status_en.html`, `wireless_en.html`, `port_en.html`,
  …) is identical across many vendors using these modules, so its docs
  are useful for understanding the network/serial bridge.
