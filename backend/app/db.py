import time
from pathlib import Path

import aiosqlite


SCHEMA = """
CREATE TABLE IF NOT EXISTS measurements (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp       INTEGER NOT NULL,
    datalogger_mid  TEXT NOT NULL,
    module_serial   TEXT NOT NULL,
    power_w         REAL NOT NULL,
    energy_kwh      REAL NOT NULL,
    dc_v            REAL NOT NULL,
    ac_v            REAL NOT NULL,
    freq_hz         REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_ts        ON measurements(timestamp);
CREATE INDEX IF NOT EXISTS idx_module_ts ON measurements(module_serial, timestamp);
"""


class DB:
    def __init__(self, path: str):
        self.path = path

    async def init(self):
        Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        async with aiosqlite.connect(self.path) as db:
            await db.executescript(SCHEMA)
            await db.commit()

    async def insert_measurement(self, ts: int, mid: str, modules: list[dict]):
        rows = [
            (ts, mid, m["serial"], m["power_w"], m["energy_kwh"],
             m["dc_v"], m["ac_v"], m["freq_hz"])
            for m in modules
        ]
        async with aiosqlite.connect(self.path) as db:
            await db.executemany(
                """INSERT INTO measurements
                   (timestamp, datalogger_mid, module_serial,
                    power_w, energy_kwh, dc_v, ac_v, freq_hz)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                rows,
            )
            await db.commit()

    async def latest_per_module(self) -> list[dict]:
        async with aiosqlite.connect(self.path) as db:
            db.row_factory = aiosqlite.Row
            async with db.execute(
                """
                SELECT m1.* FROM measurements m1
                JOIN (
                    SELECT module_serial, MAX(timestamp) AS max_ts
                    FROM measurements
                    GROUP BY module_serial
                ) m2
                  ON m1.module_serial = m2.module_serial
                 AND m1.timestamp     = m2.max_ts
                ORDER BY m1.module_serial
                """
            ) as cur:
                return [dict(r) for r in await cur.fetchall()]

    async def range_rows(self, since: int, until: int) -> list[dict]:
        async with aiosqlite.connect(self.path) as db:
            db.row_factory = aiosqlite.Row
            async with db.execute(
                "SELECT * FROM measurements WHERE timestamp >= ? AND timestamp < ? ORDER BY timestamp",
                (since, until),
            ) as cur:
                return [dict(r) for r in await cur.fetchall()]

    async def cleanup(self, max_age_hours: int) -> int:
        cutoff = int(time.time()) - max_age_hours * 3600
        async with aiosqlite.connect(self.path) as db:
            cur = await db.execute(
                "DELETE FROM measurements WHERE timestamp < ?", (cutoff,)
            )
            await db.commit()
            return cur.rowcount or 0
