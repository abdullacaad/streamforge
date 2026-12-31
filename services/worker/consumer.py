from collections.abc import AsyncIterable
from typing import Protocol

from services.worker.processor import Worker


class Message(Protocol):
    value: bytes | None


class Consumer(AsyncIterable[Message], Protocol):
    async def commit(self) -> None: ...


async def consume(consumer: Consumer, worker: Worker) -> None:
    """Commit only after handling. An error propagates, leaving the offset uncommitted."""
    async for message in consumer:
        await worker.handle(message.value or b"")
        await consumer.commit()
