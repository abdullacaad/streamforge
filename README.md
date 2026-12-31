# StreamForge (step 2)

Event-driven order processing on a Kafka-compatible broker (Redpanda). Python 3.12.

## Architecture

    client -> POST /orders -> API -> [order.created] -> worker
    worker -> [payment.authorized] -> [inventory.reserved] -> [order.completed]
    invalid input -> [orders.dlq]

- `shared/events.py`: versioned (`version: 1`) Pydantic contracts.
- `shared/broker.py`: `Producer` protocol, Kafka and in-memory implementations.
- `services/api`: `POST /orders` (202, or 503 if publishing fails), `GET /health`, `GET /metrics`.
- `services/worker`: processing, idempotency store, dead-letter handler, consume loop.

### Delivery guarantees
Delivery is at-least-once. The idempotency key `order.created:<order_id>` is stored in SQLite
only after all three events publish. A crash part-way can re-publish events; their `event_id`
is deterministic, so downstream consumers can de-duplicate. Invalid messages go to `orders.dlq`
with the reason and original bytes (base64). The DLQ may contain customer data.

### Current limits
Payment and inventory are simulated and always succeed. One worker instance. No API-level
idempotency (a repeated POST creates a new order). `/health` is liveness only. The worker
exposes no metrics. A broker error stops the worker; restart it to retry. No authentication.

## Tests (no broker needed)

    python3.12 -m venv .venv
    source .venv/bin/activate
    pip install -r requirements-dev.txt
    ruff check .
    ruff format --check .
    pytest -q

## Run the full stack (Docker Compose v2)

    cp .env.example .env      # optional: change host ports
    make up                   # build and start
    make smoke                # post an order, wait for order.completed
    docker compose ps -a      # topic-init should show Exited (0)
    docker compose logs -f api worker
    make down                 # stop; add -v to `docker compose down` to delete data

Start order: `redpanda` (healthy), then `topic-init` (creates the five topics and exits), then
`api` and `worker`. The API healthcheck calls `/health`. The worker healthcheck reads a heartbeat
file: it shows the process's event loop is running, not that messages are being consumed.
`make test` and `make lint` need the virtualenv from the Tests section.

Without `make`, run the commands listed in `Makefile` directly.

API only, without a broker: `BROKER=memory uvicorn services.api.main:app`

## Reliability (step 3)
- Publish retries: exponential backoff with jitter (`shared/retry.py`, 3 attempts), async variant used by the API.
- API idempotency: send `Idempotency-Key` on POST /orders; a repeated key returns the same order without publishing again (in-memory store, per process).
- DLQ replay: export DLQ envelopes as JSON lines, review with `python -m scripts.replay_dlq dlq.jsonl` (dry-run), then `--apply` with KAFKA_BOOTSTRAP_SERVERS set to republish original bytes to order.created. Worker idempotency de-duplicates already-processed orders.
- Schema contracts: event JSON fields and version=1 pinned by tests.
