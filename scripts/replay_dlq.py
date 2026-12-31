"""Replay dead-lettered messages back to order.created.

Dry-run by default: prints what would be replayed. --apply republishes the
original bytes. Reads DLQ envelopes (reason/original_base64/failed_at) from a
JSON-lines file exported from the DLQ topic, so it works without a live broker
for review; with --apply and KAFKA_BOOTSTRAP_SERVERS set it publishes via
aiokafka. Original bytes are republished unchanged (event IDs preserved, so
worker idempotency de-duplicates already-processed orders).
"""

import argparse
import base64
import json
import os
import sys


def load_envelopes(path: str) -> list[dict]:
    envelopes = []
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line:
                envelopes.append(json.loads(line))
    return envelopes


def plan_replay(envelopes: list[dict]) -> list[bytes]:
    payloads = []
    for env in envelopes:
        payloads.append(base64.b64decode(env["original_base64"]))
    return payloads


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", help="JSON-lines DLQ export")
    parser.add_argument("--apply", action="store_true", help="actually republish (default dry-run)")
    parser.add_argument("--topic", default="order.created")
    args = parser.parse_args(argv)

    payloads = plan_replay(load_envelopes(args.file))
    print(f"{len(payloads)} message(s) would be replayed to {args.topic}")
    if not args.apply:
        print("dry-run only; pass --apply to republish")
        return 0
    servers = os.environ.get("KAFKA_BOOTSTRAP_SERVERS")
    if not servers:
        print("KAFKA_BOOTSTRAP_SERVERS not set; cannot apply", file=sys.stderr)
        return 2
    import asyncio

    async def publish_all() -> None:
        from aiokafka import AIOKafkaProducer

        producer = AIOKafkaProducer(bootstrap_servers=servers, acks="all", enable_idempotence=True)
        await producer.start()
        try:
            for payload in payloads:
                await producer.send_and_wait(args.topic, payload)
        finally:
            await producer.stop()

    asyncio.run(publish_all())
    print(f"replayed {len(payloads)} message(s) to {args.topic}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
