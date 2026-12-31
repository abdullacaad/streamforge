import pytest
from fastapi.testclient import TestClient

from services.api.app import create_app
from shared.broker import InMemoryProducer
from shared.events import parse_event
from tests.helpers import ORDER


def test_post_order_publishes_event():
    producer = InMemoryProducer()
    with TestClient(create_app(producer)) as client:
        response = client.post("/orders", json=ORDER)
    assert response.status_code == 202
    [(topic, key, value)] = producer.messages
    event = parse_event(value)
    assert topic == event.event_type == "order.created"
    assert key == response.json()["order_id"] == str(event.order_id)
    assert event.version == 1


@pytest.mark.parametrize(
    "body",
    [
        {},
        {**ORDER, "items": []},
        {**ORDER, "extra": 1},
        {**ORDER, "items": [{"sku": "A", "quantity": 0, "unit_price": "1.00"}]},
    ],
)
def test_invalid_order_rejected(body):
    producer = InMemoryProducer()
    with TestClient(create_app(producer)) as client:
        assert client.post("/orders", json=body).status_code == 422
    assert producer.messages == []


def test_health_and_metrics():
    with TestClient(create_app(InMemoryProducer())) as client:
        assert client.get("/health").json() == {"status": "ok"}
        client.post("/orders", json=ORDER)
        assert "orders_accepted_total 1.0" in client.get("/metrics").text


def test_broker_failure_returns_503():
    class Broken(InMemoryProducer):
        async def publish(self, topic, key, value):
            raise ConnectionError

    with TestClient(create_app(Broken())) as client:
        assert client.post("/orders", json=ORDER).status_code == 503
        assert "orders_publish_failed_total 1.0" in client.get("/metrics").text
