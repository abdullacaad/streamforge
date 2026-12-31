import asyncio
from decimal import Decimal
from types import SimpleNamespace

import pytest

from services.worker.consumer import consume
from services.worker.processor import Result, Worker
from services.worker.store import InMemoryStore
from shared.broker import InMemoryProducer
from shared.events import parse_event, serialize
from tests.helpers import order_event


def make_worker(producer=None):
    return Worker(producer or InMemoryProducer(), InMemoryStore())


def test_order_produces_three_events_in_order():
    worker, order = make_worker(), order_event()
    assert asyncio.run(worker.handle(serialize(order))) == Result.PROCESSED
    events = [parse_event(v) for _, _, v in worker.producer.messages]
    assert [e.event_type for e in events] == [
        "payment.authorized",
        "inventory.reserved",
        "order.completed",
    ]
    assert [t for t, _, _ in worker.producer.messages] == [e.event_type for e in events]
    assert all(e.order_id == order.order_id and e.version == 1 for e in events)
    assert events[0].amount == Decimal("19.98")


class FakeConsumer:
    def __init__(self, *values):
        self.values, self.commits = values, 0

    async def __aiter__(self):
        for value in self.values:
            yield SimpleNamespace(value=value)

    async def commit(self):
        self.commits += 1


def test_consumer_commits_each_handled_message():
    worker = make_worker()
    consumer = FakeConsumer(serialize(order_event()), b"bad", None)
    asyncio.run(consume(consumer, worker))
    assert consumer.commits == 3


def test_consumer_does_not_commit_on_publish_failure():
    class Broken(InMemoryProducer):
        async def publish(self, topic, key, value):
            raise ConnectionError

    consumer = FakeConsumer(serialize(order_event()))
    with pytest.raises(ConnectionError):
        asyncio.run(consume(consumer, make_worker(Broken())))
    assert consumer.commits == 0
