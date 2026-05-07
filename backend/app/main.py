import asyncio
import logging
import time
from contextlib import asynccontextmanager
from datetime import datetime, timedelta
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .collector import Collector, cleanup_loop
from .config import config
from .db import DB

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
log = logging.getLogger("envertech")

db = DB(config.DB_PATH)
collector = Collector(db)


@asynccontextmanager
async def lifespan(_: FastAPI):
    if not config.HOST:
        raise RuntimeError("ENVERTECH_HOST is required")
    await db.init()
    tasks = [
        asyncio.create_task(collector.run(), name="collector"),
        asyncio.create_task(cleanup_loop(db), name="cleanup"),
    ]
    try:
        yield
    finally:
        for t in tasks:
            t.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)


app = FastAPI(title="Envertech Reader", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


def _midnight_local(days_offset: int = 0) -> int:
    """Unix timestamp for local midnight, optionally offset by N days."""
    now = datetime.now().astimezone()
    midnight = now.replace(hour=0, minute=0, second=0, microsecond=0)
    return int((midnight + timedelta(days=days_offset)).timestamp())


@app.get("/api/health")
async def health():
    age = (
        int(time.time()) - collector.last_frame_ts
        if collector.last_frame_ts
        else None
    )
    return {
        "status": "ok",
        "host": config.HOST,
        "port": config.PORT,
        "max_cache_hours": config.MAX_CACHE_HOURS,
        "last_frame_ts": collector.last_frame_ts or None,
        "last_frame_age_s": age,
        "frames_seen": collector.frames_seen,
    }


@app.get("/api/config")
async def get_config():
    return {
        "host": config.HOST,
        "port": config.PORT,
        "max_cache_hours": config.MAX_CACHE_HOURS,
    }


@app.get("/api/current")
async def current():
    rows = await db.latest_per_module()
    return {"timestamp": int(time.time()), "modules": rows}


@app.get("/api/today")
async def today():
    since = _midnight_local()
    until = since + 86400
    rows = await db.range_rows(since, until)

    grouped: dict[str, list[dict]] = {}
    for r in rows:
        grouped.setdefault(r["module_serial"], []).append(r)

    modules = []
    for serial in sorted(grouped):
        recs = grouped[serial]
        recs.sort(key=lambda r: r["timestamp"])
        energy = max(0.0, recs[-1]["energy_kwh"] - recs[0]["energy_kwh"])
        modules.append({
            "serial": serial,
            "energy_today_kwh": energy,
            "samples": [
                {"t": r["timestamp"], "p": r["power_w"]} for r in recs
            ],
        })
    return {"since": since, "until": until, "modules": modules}


@app.get("/api/range")
async def range_(days: int = Query(7, ge=1, le=90)):
    """Daily energy per module for the last `days` days, including today."""
    since = _midnight_local(-(days - 1))
    until = _midnight_local(1)  # tomorrow's midnight
    rows = await db.range_rows(since, until)

    buckets: dict[tuple[str, int], list[dict]] = {}
    for r in rows:
        d = datetime.fromtimestamp(r["timestamp"]).astimezone()
        day_start = int(d.replace(hour=0, minute=0, second=0, microsecond=0).timestamp())
        buckets.setdefault((r["module_serial"], day_start), []).append(r)

    modules = sorted({k[0] for k in buckets})
    daily = []
    for i in range(days):
        day_start = _midnight_local(-(days - 1 - i))
        entry = {"day": day_start, "modules": {}}
        for s in modules:
            recs = buckets.get((s, day_start), [])
            if recs:
                recs.sort(key=lambda r: r["timestamp"])
                entry["modules"][s] = max(
                    0.0, recs[-1]["energy_kwh"] - recs[0]["energy_kwh"]
                )
            else:
                entry["modules"][s] = 0.0
        daily.append(entry)
    return {"days": days, "modules": modules, "daily": daily}


# --- Static frontend (built into the image at /app/static) -------------------

STATIC_DIR = Path(config.STATIC_DIR)
if STATIC_DIR.exists() and (STATIC_DIR / "index.html").exists():
    assets = STATIC_DIR / "assets"
    if assets.exists():
        app.mount("/assets", StaticFiles(directory=str(assets)), name="assets")

    @app.get("/")
    async def root():
        return FileResponse(str(STATIC_DIR / "index.html"))

    @app.get("/{path:path}")
    async def spa(path: str):
        if path.startswith("api/"):
            raise HTTPException(status_code=404)
        f = STATIC_DIR / path
        if f.is_file():
            return FileResponse(str(f))
        return FileResponse(str(STATIC_DIR / "index.html"))
