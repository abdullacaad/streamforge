import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from uuid import UUID, uuid4

from fastapi import FastAPI, Header, HTTPException, Response
from prometheus_client import CONTENT_TYPE_LATEST, CollectorRegistry, Counter, generate_latest
from pydantic import BaseModel, ConfigDict, Field

from shared.broker import Producer
from shared.events import Identifier, OrderCreated, OrderItem, serialize
from shared.retry import RetryPolicy, execute_with_retry_async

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
    seen_keys: dict[str, OrderAccepted] = {}
    retry_policy = RetryPolicy(max_attempts=3, base_delay_seconds=0.1, max_delay_seconds=2.0)

    @app.post("/orders", status_code=202)
    async def create_order(
        request: OrderRequest,
        idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    ) -> OrderAccepted:
        if idempotency_key is not None:
            if not idempotency_key.strip():
                raise HTTPException(400, "Idempotency-Key header cannot be blank")
            if idempotency_key in seen_keys:
                return seen_keys[idempotency_key]
        event = OrderCreated(order_id=uuid4(), **request.model_dump())
        try:
            await execute_with_retry_async(
                lambda: producer.publish(event.event_type, str(event.order_id), serialize(event)),
                retry_policy,
                operation_name="publish order.created",
            )
        except Exception as exc:
            failed.inc()
            log.exception("publish failed")
            raise HTTPException(503, "event broker unavailable") from exc
        accepted.inc()
        result = OrderAccepted(order_id=event.order_id, event_id=event.event_id)
        if idempotency_key is not None:
            seen_keys[idempotency_key] = result
        return result

    @app.get("/health")
    async def health() -> dict[str, str]:
        """Liveness only; does not check the broker."""
        return {"status": "ok"}

    @app.get("/metrics")
    async def metrics() -> Response:
        return Response(generate_latest(registry), media_type=CONTENT_TYPE_LATEST)

    return app
