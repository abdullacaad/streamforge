import asyncio
import base64
import json

import pytest
from fastapi.testclient import TestClient

from scripts.replay_dlq import load_envelopes, plan_replay
from services.api.app import create_app
from shared.broker import InMemoryProducer
from shared.events import (
    InventoryReserved,
    OrderCompleted,
    OrderCreated,
    OrderItem,
    PaymentAuthorized,
    parse_event,
    serialize,
)
from shared.retry import RetryPolicy, TransientError, execute_with_retry, execute_with_retry_async
from tests.helpers import ORDER, order_event


def test_retry_succeeds_after_transient_failures():
    sleeps, attempts = [], 0

    def flaky():
        nonlocal attempts
        attempts += 1
        if attempts < 3:
            raise TransientError("boom")
        return "ok"

    policy = RetryPolicy(max_attempts=3, base_delay_seconds=0.1, jitter_ratio=0.0)
    assert execute_with_retry(flaky, policy, sleep_fn=sleeps.append) == "ok"
    assert attempts == 3 and sleeps == [0.1, 0.2]


def test_retry_gives_up_after_max_attempts():
    policy = RetryPolicy(max_attempts=2, base_delay_seconds=0.0, jitter_ratio=0.0)
    with pytest.raises(TransientError):
        execute_with_retry(
            lambda: (_ for _ in ()).throw(TransientError("x")), policy, sleep_fn=lambda _: None
        )


def test_retry_async():
    attempts = 0

    async def flaky():
        nonlocal attempts
        attempts += 1
        if attempts < 2:
            raise ConnectionError("down")
        return "ok"

    async def no_sleep(_):
        return None

    policy = RetryPolicy(max_attempts=3, base_delay_seconds=0.0, jitter_ratio=0.0)
    assert asyncio.run(execute_with_retry_async(flaky, policy, sleep_fn=no_sleep)) == "ok"


def test_api_idempotency_key_replays_same_order():
    producer = InMemoryProducer()
    with TestClient(create_app(producer)) as client:
        first = client.post("/orders", json=ORDER, headers={"Idempotency-Key": "k-1"})
        second = client.post("/orders", json=ORDER, headers={"Idempotency-Key": "k-1"})
    assert first.status_code == second.status_code == 202
    assert first.json() == second.json()
    assert len(producer.messages) == 1


def test_event_contracts_round_trip_and_version():
    event = order_event()
    for ev in (
        event,
        PaymentAuthorized(order_id=event.order_id, amount=event.total),
        InventoryReserved(order_id=event.order_id, items=event.items),
        OrderCompleted(order_id=event.order_id),
    ):
        parsed = parse_event(serialize(ev))
        assert parsed.event_type == ev.event_type
        assert parsed.version == 1
        assert set(json.loads(serialize(ev))) >= {
            "event_id",
            "event_type",
            "version",
            "order_id",
            "occurred_at",
        }


def test_dlq_replay_plan_decodes_original(tmp_path):
    raw = serialize(order_event())
    envelope = {
        "reason": "bad",
        "original_base64": base64.b64encode(raw).decode(),
        "failed_at": "x",
    }
    path = tmp_path / "dlq.jsonl"
    path.write_text(json.dumps(envelope) + "\n")
    assert plan_replay(load_envelopes(str(path))) == [raw]
    assert isinstance(parse_event(raw), OrderCreated)
    assert OrderItem(sku="A", quantity=1, unit_price="1.00").sku == "A"
