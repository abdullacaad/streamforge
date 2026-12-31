"""File heartbeat for the container healthcheck: shows the event loop is running."""

import asyncio
import os
import sys
import time
from pathlib import Path

HEARTBEAT = Path(os.getenv("HEARTBEAT_FILE", "/tmp/worker.heartbeat"))


async def beat(path: Path = HEARTBEAT, interval: float = 5) -> None:
    while True:
        path.touch()  # noqa: ASYNC240 (instant metadata write)
        await asyncio.sleep(interval)


def is_fresh(path: Path = HEARTBEAT, max_age: float = 20) -> bool:
    try:
        return time.time() - path.stat().st_mtime < max_age
    except FileNotFoundError:
        return False


if __name__ == "__main__":
    sys.exit(0 if is_fresh() else 1)
