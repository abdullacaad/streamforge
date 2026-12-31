# StreamForge

**An event-driven order-processing platform built with Python, FastAPI, Kafka-compatible messaging, and Kubernetes deployment assets.**

StreamForge demonstrates an asynchronous order lifecycle: an API accepts orders, publishes versioned events, and a worker processes downstream transitions with idempotency and dead-letter handling.

> **Project status:** This repository includes local development, observability, Kubernetes/Helm, CI, and a simulated Streamlit console. The Streamlit console uses illustrative in-process data; it is not a live operational dashboard. Production readiness, broker HA, secrets management, and end-to-end deployment must be validated in the target environment.

## Architecture

```mermaid
flowchart LR
    Client[Client] --> API[FastAPI API]
    API -->|order.created| Broker[(Redpanda / Kafka)]
    Broker --> Worker[Async Worker]
    Worker -->|payment.authorized| Broker
    Worker -->|inventory.reserved| Broker
    Worker -->|order.completed| Broker
    Worker -->|failures| DLQ[(orders.dlq)]
    Worker --> Idem[(SQLite idempotency)]
    API --> Metrics[Prometheus metrics]
    Worker --> Metrics
    Metrics --> Prom[Prometheus]
    Prom --> Grafana[Grafana]
    Dashboard[Streamlit demo console] -. simulated data .-> DemoData[In-process sample data]
```

## Features

- FastAPI order API with `POST /orders`, `/health`, and Prometheus `/metrics`.
- Event-driven order flow using a Kafka-compatible broker (Redpanda in local Compose).
- Versioned Pydantic event contracts in `shared/events.py`.
- Async producer protocol in `shared/broker.py`.
- Retry utilities and worker-side SQLite idempotency.
- Order lifecycle events: `order.created`, `payment.authorized`, `inventory.reserved`, and `order.completed`.
- Dead-letter topic: `orders.dlq`.
- Structured JSON logging and worker Prometheus metrics.
- Prometheus scrape configuration, alert rules, and Grafana dashboard definition.
- Kubernetes base manifests and dev/prod Kustomize overlays.
- Helm chart with configurable API, worker, and optional Redpanda.
- GitHub Actions CI for Ruff, pytest, YAML parsing, Docker builds, Trivy scanning, and conditional GHCR publishing.
- Streamlit dark-console demo with topic flow, order funnel, worker status, and DLQ sample views.

## Quickstart: Docker Compose

Prerequisites: Docker Engine and Docker Compose plugin.

```bash
docker compose up --build
```

Check the API:

```bash
curl -fsS http://localhost:8000/health
curl -fsS http://localhost:8000/metrics
```

Create an order using the request schema currently defined by the API:

```bash
curl -i -X POST http://localhost:8000/orders \
  -H 'Content-Type: application/json' \
  -d '<replace-with-valid-order-json>'
```

The request body is intentionally a placeholder: use the current Pydantic request model rather than assuming a fixed payload shape.

Inspect services and logs:

```bash
docker compose ps
docker compose logs -f api worker
```

## Tests and development

The project uses Python 3.12. Install the existing dependency files:

```bash
python -m pip install -r requirements.txt -r requirements-dev.txt
python -m pytest -q
ruff check .
ruff format --check .
```

The test suite covers the project contracts and service behavior as implemented in the repository. Run it against the current checkout; test counts may change as the project evolves.

## CI and container publishing

GitHub Actions workflow: `.github/workflows/ci.yml`.

Jobs:

1. Ruff lint and formatting checks.
2. Pytest on Python 3.12 with pip caching.
3. YAML syntax parsing for Kubernetes, Helm metadata/values, observability, and Compose files.
4. API/worker Docker build matrix and Trivy CRITICAL vulnerability scan (`ignore-unfixed`).
5. Run summary.

On pushes to `main`, the workflow is configured to publish these images to GHCR with commit-SHA and `latest` tags:

- `ghcr.io/abdullacaad/streamforge-api`
- `ghcr.io/abdullacaad/streamforge-worker`

Publishing depends on successful CI, valid Dockerfiles, repository permissions, and GHCR package configuration.

## Kubernetes and Helm

Kustomize development deployment:

```bash
kubectl apply -k k8s/overlays/dev
kubectl -n streamforge get pods,services
```

Production-shaped Kustomize configuration:

```bash
kubectl apply -k k8s/overlays/prod
```

Helm:

```bash
helm upgrade --install streamforge charts/streamforge \
  --namespace streamforge --create-namespace
```

Production values:

```bash
helm upgrade --install streamforge charts/streamforge \
  --namespace streamforge --create-namespace \
  -f charts/streamforge/values-prod.yaml
```

The Helm production values disable the bundled Redpanda and expect an externally managed broker address to be configured. The Kustomize production overlay still inherits the single-node Redpanda base resource and is not a production broker topology.

See [`docs/kubernetes.md`](docs/kubernetes.md) for kind bootstrap, deployment checks, and rollback instructions.

## Observability

The observability Compose overlay can be started with:

```bash
docker compose -f docker-compose.yml -f docker-compose.observability.yml up --build
```

- Prometheus: `http://localhost:9090`
- Grafana: `http://localhost:3000`
- API metrics: `http://localhost:8000/metrics`
- Worker metrics: port `9101` inside the Compose network

Included assets:

- `shared/logging_config.py` — JSON structured logging.
- `services/worker/metrics.py` — worker outcome counters, processing histogram, and HTTP exporter.
- `observability/prometheus.yml` — scrape jobs.
- `observability/alert_rules.yml` — DLQ growth, publish failures, and worker-down alerts.
- `observability/grafana-dashboard.json` — dashboard definition.

See [`docs/observability.md`](docs/observability.md). Confirm metric names and exporter startup in the running services before relying on alerts.

## Streamlit event-flow demo

A separate dashboard image can be built from the repository root:

```bash
docker build -f services/dashboard/Dockerfile -t streamforge-dashboard:local .
docker run --rm -p 8501:8501 streamforge-dashboard:local
```

Open `http://localhost:8501`.

The dashboard is deliberately labelled **SIMULATED DATA**. Topic throughput, lag, order funnel counts, DLQ entries, and worker health are sample values returned by pure functions in `services/dashboard/data.py`. The dashboard does not connect to Redpanda, FastAPI, worker metrics, Prometheus, or SQLite. It is a UI demonstration, not a source of operational truth.

## Reliability model

- Event contracts are versioned Pydantic models.
- The worker uses idempotency state to reduce duplicate processing.
- Retry helpers provide a common retry mechanism.
- Failed events can be directed to `orders.dlq` for investigation.
- Prometheus counters and processing-duration histogram support basic operational visibility.

These mechanisms do not by themselves guarantee exactly-once effects across external systems. Production correctness depends on transaction boundaries, idempotency-key lifecycle, broker acknowledgement semantics, retry policy, and downstream service behavior.

## Honest limits and production considerations

- The included Redpanda configuration is a single-node local-development setup, not a highly available production cluster.
- The sample Kubernetes Redpanda StatefulSet is not a production storage/replication design.
- No real production secrets, TLS, network policies, autoscaling, PodDisruptionBudgets, backup/restore, or disaster recovery are supplied by these additions.
- The dashboard is simulated and not wired to live telemetry.
- DLQ replay requires a reviewed operational process; the demo dashboard does not replay messages.
- Metric names and alert expressions must be checked against the actual running API and worker exporters.
- GHCR publishing, Docker image availability, Helm rendering, and live cluster behavior require validation in GitHub/target infrastructure.
- Resource requests/limits are starting values and need workload-specific tuning.
- This project is an engineering demonstration, not a claim of production certification or guaranteed delivery semantics.

## Development history

StreamForge was built step by step, with AI assistance used during implementation, review, and documentation. The resulting code, tests, deployment assets, and operational behavior should still be independently reviewed and verified by maintainers.

## Documentation

- [`docs/observability.md`](docs/observability.md)
- [`docs/kubernetes.md`](docs/kubernetes.md)
- [`docs/ci.md`](docs/ci.md)
- [`docs/runbook.md`](docs/runbook.md)
