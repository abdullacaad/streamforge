"""Order processing. Payment and inventory are simulated (always succeed)."""

import base64
import json
import logging
from datetime import UTC, datetime
from enum import StrEnum

from pydantic import ValidationError

from services.worker import metrics as worker_metrics
from services.worker.store import IdempotencyStore
from shared.broker import Producer
from shared.events import (
    DLQ_TOPIC,
    InventoryReserved,
    OrderCompleted,
    OrderCreated,
    PaymentAuthorized,
    derived_id,
    parse_event,
    serialize,
)

log = logging.getLogger(__name__)


class Result(StrEnum):
    PROCESSED = "processed"
    DUPLICATE = "duplicate"
    DEAD_LETTERED = "dead_lettered"


class Worker:
    def __init__(self, producer: Producer, store: IdempotencyStore) -> None:
        self.producer = producer
        self.store = store

    async def handle(self, raw: bytes) -> Result:
        try:
            event = parse_event(raw)
        except ValidationError as exc:
            errors = exc.errors(include_url=False, include_input=False, include_context=False)
            return await self.dead_letter(raw, json.dumps(errors, default=str))
        if not isinstance(event, OrderCreated):
            return await self.dead_letter(raw, f"unexpected event type: {event.event_type}")

        key = f"order.created:{event.order_id}"
        if self.store.seen(key):
            worker_metrics.record_duplicate()
            return Result.DUPLICATE

        order_id = event.order_id
        outputs = (
            PaymentAuthorized(
                order_id=order_id,
                event_id=derived_id(order_id, "payment.authorized"),
                amount=event.total,
            ),
            InventoryReserved(
                order_id=order_id,
                event_id=derived_id(order_id, "inventory.reserved"),
                items=event.items,
            ),
            OrderCompleted(order_id=order_id, event_id=derived_id(order_id, "order.completed")),
        )
        for output in outputs:
            await self.producer.publish(output.event_type, str(order_id), serialize(output))
        # Marked only after every publish succeeded: at-least-once delivery.
        self.store.mark(key)
        worker_metrics.record_processed()
        return Result.PROCESSED

    async def dead_letter(self, raw: bytes, reason: str) -> Result:
        envelope = {
            "reason": reason,
            "original_base64": base64.b64encode(raw).decode(),
            "failed_at": datetime.now(UTC).isoformat(),
        }
        await self.producer.publish(DLQ_TOPIC, "invalid", json.dumps(envelope).encode())
        log.warning("dead-lettered message: %s", reason)
        worker_metrics.record_dead_lettered()
        return Result.DEAD_LETTERED
