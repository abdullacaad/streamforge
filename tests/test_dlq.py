import asyncio
import base64
import json

import pytest

from services.worker.processor import Result, Worker
from services.worker.store import InMemoryStore
from shared.broker import InMemoryProducer
from shared.events import DLQ_TOPIC, OrderCompleted, serialize
from tests.helpers import order_event


def mutated(**changes):
    data = json.loads(serialize(order_event())) | changes
    return json.dumps(data).encode()


@pytest.mark.parametrize(
    "raw",
    [
        b"",
        b"not json",
        b"\xff\xfe",
        mutated(version=2),
        mutated(event_type="order.unknown"),
        mutated(items=[]),
        serialize(OrderCompleted(order_id=order_event().order_id)),
    ],
    ids=["empty", "not-json", "not-utf8", "version", "type", "no-items", "wrong-event"],
)
def test_invalid_message_is_dead_lettered(raw):
    worker = Worker(InMemoryProducer(), InMemoryStore())
    assert asyncio.run(worker.handle(raw)) == Result.DEAD_LETTERED
    [(topic, _, value)] = worker.producer.messages
    envelope = json.loads(value)
    assert topic == DLQ_TOPIC
    assert envelope["reason"]
    assert base64.b64decode(envelope["original_base64"]) == raw
