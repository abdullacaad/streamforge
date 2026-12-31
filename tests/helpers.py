from uuid import uuid4

from shared.events import OrderCreated, OrderItem

ORDER = {"customer_id": "c-1", "items": [{"sku": "A", "quantity": 2, "unit_price": "9.99"}]}


def order_event() -> OrderCreated:
    return OrderCreated(
        order_id=uuid4(),
        customer_id="c-1",
        items=[OrderItem(sku="A", quantity=2, unit_price="9.99")],
    )
