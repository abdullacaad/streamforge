import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from uuid import UUID, uuid4

from fastapi import FastAPI, HTTPException, Response
from prometheus_client import CONTENT_TYPE_LATEST, CollectorRegistry, Counter, generate_latest
from pydantic import BaseModel, ConfigDict, Field

from shared.broker import Producer
from shared.events import Identifier, OrderCreated, OrderItem, serialize

log = logging.getLogger(__name__)


class OrderRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    customer_id: Identifier
    items: list[OrderItem] = Field(min_length=1, max_length=100)


class OrderAccepted(BaseModel):
    order_id: UUID
    event_id: UUID


def create_app(producer: Producer) -> FastAPI:
    registry = CollectorRegistry()
    accepted = Counter("orders_accepted", "Orders published", registry=registry)
    failed = Counter("orders_publish_failed", "Publish failures", registry=registry)

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        await producer.start()
        try:
            yield
        finally:
            await producer.stop()

    app = FastAPI(title="StreamForge API", lifespan=lifespan)

    @app.post("/orders", status_code=202)
    async def create_order(request: OrderRequest) -> OrderAccepted:
        event = OrderCreated(order_id=uuid4(), **request.model_dump())
        try:
            await producer.publish(event.event_type, str(event.order_id), serialize(event))
        except Exception as exc:
            failed.inc()
            log.exception("publish failed")
            raise HTTPException(503, "event broker unavailable") from exc
        accepted.inc()
        return OrderAccepted(order_id=event.order_id, event_id=event.event_id)

    @app.get("/health")
    async def health() -> dict[str, str]:
        """Liveness only; does not check the broker."""
        return {"status": "ok"}

    @app.get("/metrics")
    async def metrics() -> Response:
        return Response(generate_latest(registry), media_type=CONTENT_TYPE_LATEST)

    return app
