import asyncio

import pytest

from services.worker.processor import Result, Worker
from services.worker.store import InMemoryStore, SqliteStore
from shared.broker import InMemoryProducer
from shared.events import parse_event, serialize
from tests.helpers import order_event


def test_redelivery_is_ignored():
    worker = Worker(InMemoryProducer(), InMemoryStore())
    raw = serialize(order_event())
    assert asyncio.run(worker.handle(raw)) == Result.PROCESSED
    assert asyncio.run(worker.handle(raw)) == Result.DUPLICATE
    assert len(worker.producer.messages) == 3


def test_partial_failure_is_retried_with_same_event_ids():
    class FailsOnce(InMemoryProducer):
        failed = False

        async def publish(self, topic, key, value):
            if topic == "inventory.reserved" and not self.failed:
                self.failed = True
                raise ConnectionError
            await super().publish(topic, key, value)

    worker = Worker(FailsOnce(), InMemoryStore())
    raw = serialize(order_event())
    with pytest.raises(ConnectionError):
        asyncio.run(worker.handle(raw))
    assert asyncio.run(worker.handle(raw)) == Result.PROCESSED
    ids = [parse_event(v).event_id for _, _, v in worker.producer.messages]
    assert len(ids) == 4
    assert ids[0] == ids[1]  # payment.authorized, published twice


def test_sqlite_store_survives_restart(tmp_path):
    path = str(tmp_path / "keys.db")
    raw = serialize(order_event())
    for expected in (Result.PROCESSED, Result.DUPLICATE):
        store = SqliteStore(path)
        worker = Worker(InMemoryProducer(), store)
        assert asyncio.run(worker.handle(raw)) == expected
        store.close()
