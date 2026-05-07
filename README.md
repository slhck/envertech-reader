# Envertech Reader

A self-contained Docker service that reads live production data from an
Envertech Wi-Fi datalogger over the local network, caches it in SQLite, and
exposes a small dashboard plus a JSON API. No cloud, no inverter
reconfiguration.

For the reverse-engineered protocol details (frame format, fields, byte
layout) see [README_DATA.md](README_DATA.md).

## What's in the box

The container bundles two things behind a single HTTP port:

- A FastAPI backend that maintains a long-lived TCP connection to the
  datalogger on port `14889`, decodes data frames, and writes per-module
  samples to a SQLite database living in a Docker volume.
- A small React dashboard (dark mode by default) that shows the current
  power per panel, today's total, today's power curve, and a per-day energy
  bar chart for the last 3–30 days.

The default listening port is `48889` — picked to be non-obvious while still
mnemonic next to the datalogger's `14889`.

## Requirements

You need:

- Docker Engine ≥ 24 with the `compose` plugin (Docker Desktop on macOS works
  out of the box; on Linux install `docker.io` plus `docker-compose-plugin`).
- A reachable Envertech Wi-Fi datalogger on the same LAN. Find its IP with
  `arp -a` and confirm it answers on TCP port `14889`. See README_DATA.md for
  fingerprinting tips.
- About 250 MB of disk for the image and however much you want for the
  cache (a week of samples for a 2-module inverter is well under 1 MB).

## Installation

Clone the repo and copy the example environment file:

```sh
git clone <this-repo>
cd envertech-reader
cp .env.example .env
```

Edit `.env` and set at least `ENVERTECH_HOST` to the IP of your datalogger.
The other variables have working defaults.

Build the image:

```sh
docker compose build
```

The build is multi-stage: it compiles the React frontend with Vite, then
copies the static bundle into a Python image with the FastAPI backend.

## Running

Start the service detached:

```sh
docker compose up -d
```

Check it's alive:

```sh
docker compose logs -f
curl http://localhost:48889/api/health
```

Open the dashboard at <http://localhost:48889/>.

The service binds the port on `0.0.0.0`, so it's reachable from any
interface on the host. On macOS or Linux with Tailscale running, you can hit
it from your phone or any other tailnet device at
`http://<host-tailscale-ip>:48889/`. No additional networking configuration
is needed.

To stop the service:

```sh
docker compose down
```

The cached data lives in the named volume `envertech-data` and survives
restarts. To wipe it:

```sh
docker compose down -v
```

## Configuration

All configuration is via environment variables in `.env`. The full list:

- `ENVERTECH_HOST` — IP of the datalogger on your LAN. Required, no default.
- `ENVERTECH_PORT` — TCP port of the serial bridge. Default `14889`.
- `MAX_CACHE_HOURS` — how long historical samples are kept in SQLite before
  the hourly cleanup task removes them. Default `168` (one week). Bump this
  if you want the dashboard's "Week" view to look back further than a week.
- `LISTEN_PORT` — port the FastAPI/web UI listens on (and the port that
  `docker-compose.yml` publishes). Default `48889`. Change this if it
  conflicts with something else on your machine; remember to also update
  the published port in `docker-compose.yml`.
- `ADMIN_USERNAME`, `ADMIN_PASSWORD` — HTTP Basic-auth credentials for the
  datalogger's admin web UI. Not used by the current code (the TCP serial
  bridge does not require authentication) but kept here for completeness
  and possible future scraping of `status_en.html` etc.

After editing `.env`, recreate the container so it picks up the new values:

```sh
docker compose up -d --force-recreate
```

## API

The FastAPI service exposes these JSON endpoints:

- `GET /api/health` — process status, last-frame age, total frame count.
- `GET /api/config` — the host/port/cache settings the service is using.
- `GET /api/current` — latest sample per module.
- `GET /api/today` — every sample taken since local midnight, grouped per
  module, plus today's energy delta.
- `GET /api/range?days=N` — daily energy per module for the last `N` days
  (1 ≤ N ≤ 90). Older days will only have data if `MAX_CACHE_HOURS` covers
  them.

Everything else under `/` is the React dashboard.

## Notes and limits

A few things worth knowing:

- The data frame interval is set by the inverter's MCU at roughly two
  minutes. After a fresh start the dashboard will show empty charts until
  the first frame lands; this is normal.
- The TCP server in the datalogger only allows one concurrent client.
  Running this service means the official Envertech cloud uploader on the
  same datalogger will get nothing, and vice versa. They cannot coexist.
- Today's energy is computed as the difference between the first and last
  lifetime-energy reading of the day. This is accurate as long as samples
  span at least the productive part of the day.
- The dashboard's "Week" mode lets you pick 3, 7, 14, or 30 days. To use 30
  days meaningfully, set `MAX_CACHE_HOURS=720` or higher.
