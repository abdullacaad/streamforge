import asyncio
import logging
import os

from aiokafka import AIOKafkaConsumer

from services.worker.consumer import consume
from services.worker.heartbeat import beat
from services.worker.processor import Worker
from services.worker.store import SqliteStore
from shared.broker import KafkaProducer, bootstrap_servers


async def run() -> None:
    producer = KafkaProducer(bootstrap_servers())
    consumer = AIOKafkaConsumer(
        "order.created",
        bootstrap_servers=bootstrap_servers(),
        group_id="order-worker",
        enable_auto_commit=False,
        auto_offset_reset="earliest",
    )
    store = SqliteStore(os.getenv("IDEMPOTENCY_DB", "worker.db"))
    heartbeat = None
    try:
        await producer.start()
        await consumer.start()
        heartbeat = asyncio.create_task(beat())
        await consume(consumer, Worker(producer, store))
    finally:
        if heartbeat:
            heartbeat.cancel()
        await consumer.stop()
        await producer.stop()
        store.close()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    asyncio.run(run())
