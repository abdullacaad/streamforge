import asyncio
import os

from services.worker.heartbeat import beat, is_fresh


def test_missing_or_stale_heartbeat_is_unhealthy(tmp_path):
    path = tmp_path / "hb"
    assert not is_fresh(path)
    path.touch()
    os.utime(path, (0, 0))
    assert not is_fresh(path)


def test_beat_makes_heartbeat_fresh(tmp_path):
    path = tmp_path / "hb"

    async def run():
        task = asyncio.create_task(beat(path, interval=0.01))
        await asyncio.sleep(0.02)
        task.cancel()

    asyncio.run(run())
    assert is_fresh(path)
