import asyncio
import logging
import time

from .config import config
from .db import DB
from .decoder import decode_frame, is_data_frame, split_frames

log = logging.getLogger(__name__)

# Datalogger drops idle clients after ~5–6 min; reconnect well before that.
RECV_TIMEOUT_S = 600
RECONNECT_BACKOFF_S = 5


class Collector:
    def __init__(self, db: DB):
        self.db = db
        self.last_frame_ts: int = 0
        self.frames_seen: int = 0

    async def run(self):
        while True:
            try:
                await self._connect_and_listen()
            except (OSError, asyncio.IncompleteReadError) as exc:
                log.warning("collector: %s", exc)
            except Exception:
                log.exception("collector: unexpected error")
            await asyncio.sleep(RECONNECT_BACKOFF_S)

    async def _connect_and_listen(self):
        log.info("connecting to %s:%s", config.HOST, config.PORT)
        reader, writer = await asyncio.open_connection(config.HOST, config.PORT)
        log.info("connected")
        try:
            buf = b""
            while True:
                try:
                    chunk = await asyncio.wait_for(
                        reader.read(4096), timeout=RECV_TIMEOUT_S
                    )
                except asyncio.TimeoutError:
                    log.info("idle timeout, reconnecting")
                    return
                if not chunk:
                    log.info("peer closed, reconnecting")
                    return
                buf += chunk
                frames, buf = split_frames(buf)
                for f in frames:
                    await self._handle_frame(f)
        finally:
            writer.close()
            try:
                await writer.wait_closed()
            except Exception:
                pass

    async def _handle_frame(self, frame: bytes):
        self.frames_seen += 1
        if not is_data_frame(frame):
            return
        d = decode_frame(frame)
        if not d:
            return
        ts = int(time.time())
        await self.db.insert_measurement(ts, d["datalogger_mid"], d["modules"])
        self.last_frame_ts = ts
        log.info("stored %d module record(s)", len(d["modules"]))


async def cleanup_loop(db: DB):
    while True:
        try:
            removed = await db.cleanup(config.MAX_CACHE_HOURS)
            if removed:
                log.info("pruned %d old rows", removed)
        except Exception:
            log.exception("cleanup failed")
        await asyncio.sleep(3600)
