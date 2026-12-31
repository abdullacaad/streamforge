"""Producer abstraction: a Kafka implementation and an in-memory fake."""

import os
from typing import Protocol


class Producer(Protocol):
    async def start(self) -> None: ...
    async def stop(self) -> None: ...
    async def publish(self, topic: str, key: str, value: bytes) -> None: ...


class InMemoryProducer:
    def __init__(self) -> None:
        self.messages: list[tuple[str, str, bytes]] = []

    async def start(self) -> None:
        pass

    async def stop(self) -> None:
        pass

    async def publish(self, topic: str, key: str, value: bytes) -> None:
        self.messages.append((topic, key, value))


class KafkaProducer:
    def __init__(self, bootstrap_servers: str) -> None:
        self._servers = bootstrap_servers
        self._producer = None

    async def start(self) -> None:
        from aiokafka import AIOKafkaProducer

        self._producer = AIOKafkaProducer(
            bootstrap_servers=self._servers, acks="all", enable_idempotence=True
        )
        await self._producer.start()

    async def stop(self) -> None:
        if self._producer:
            await self._producer.stop()

    async def publish(self, topic: str, key: str, value: bytes) -> None:
        if self._producer is None:
            raise RuntimeError("producer not started")
        await self._producer.send_and_wait(topic, value=value, key=key.encode())


def bootstrap_servers() -> str:
    return os.getenv("KAFKA_BOOTSTRAP_SERVERS", "localhost:19092")


def build_producer() -> Producer:
    """BROKER=memory runs the API with no broker (events are not delivered)."""
    if os.getenv("BROKER", "kafka") == "memory":
        return InMemoryProducer()
    return KafkaProducer(bootstrap_servers())
