"""Versioned event contracts shared by all services."""

from datetime import UTC, datetime
from decimal import Decimal
from typing import Annotated, Literal
from uuid import NAMESPACE_URL, UUID, uuid4, uuid5

from pydantic import BaseModel, ConfigDict, Field, TypeAdapter

DLQ_TOPIC = "orders.dlq"
Money = Annotated[Decimal, Field(gt=0, max_digits=12, decimal_places=2)]
Identifier = Annotated[str, Field(min_length=1, max_length=64)]


class Model(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class OrderItem(Model):
    sku: Identifier
    quantity: int = Field(gt=0, le=1000)
    unit_price: Money


class BaseEvent(Model):
    event_id: UUID = Field(default_factory=uuid4)
    version: Literal[1] = 1
    occurred_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    order_id: UUID


class OrderCreated(BaseEvent):
    event_type: Literal["order.created"] = "order.created"
    customer_id: Identifier
    items: list[OrderItem] = Field(min_length=1, max_length=100)

    @property
    def total(self) -> Decimal:
        return sum((i.unit_price * i.quantity for i in self.items), Decimal("0"))


class PaymentAuthorized(BaseEvent):
    event_type: Literal["payment.authorized"] = "payment.authorized"
    amount: Decimal


class InventoryReserved(BaseEvent):
    event_type: Literal["inventory.reserved"] = "inventory.reserved"
    items: list[OrderItem]


class OrderCompleted(BaseEvent):
    event_type: Literal["order.completed"] = "order.completed"


Event = Annotated[
    OrderCreated | PaymentAuthorized | InventoryReserved | OrderCompleted,
    Field(discriminator="event_type"),
]
_adapter: TypeAdapter[Event] = TypeAdapter(Event)


def parse_event(raw: bytes) -> Event:
    return _adapter.validate_json(raw)


def serialize(event: BaseEvent) -> bytes:
    return event.model_dump_json().encode()


def derived_id(order_id: UUID, event_type: str) -> UUID:
    """Stable ID, so a retried publish can be de-duplicated downstream."""
    return uuid5(NAMESPACE_URL, f"streamforge:{order_id}:{event_type}")
