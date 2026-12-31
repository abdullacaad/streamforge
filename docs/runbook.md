# StreamForge operational runbook

This runbook describes the project workflow and provides checks for a local/demo deployment. Commands assume the repository root as the working directory. Adapt names and image tags to the actual checked-in Compose/Kubernetes configuration.

## 1. Start the Compose stack

```bash
docker compose up --build -d
docker compose ps
docker compose logs --tail=100 api worker
```

Confirm the broker, API, and worker containers are healthy/ready according to the Compose configuration. If the stack has a topic-init service, inspect its completion:

```bash
docker compose logs topic-init
```

## 2. Smoke test the API

```bash
curl -fsS http://localhost:8000/health
curl -fsS http://localhost:8000/metrics
```

Submit a small test order using the API's documented request schema:

```bash
curl -i -X POST http://localhost:8000/orders \
  -H 'Content-Type: application/json' \
  -d '{"customer_id":"smoke-test","items":[{"sku":"demo-item","quantity":1}]}'
```

The JSON body above is illustrative. Replace it with a payload matching the current `OrderCreated` contract if the schema differs. Verify the response and inspect API/worker logs for the corresponding event flow.

## 3. Inspect event processing

- Confirm the order-created event is published to `orders`.
- Confirm worker logs show the expected payment/inventory/completion transitions.
- Check idempotency behavior by safely resubmitting the same idempotency key, if the API contract supports it.
- Check worker metrics at the configured metrics endpoint (default example: port 9101).
- Use the Prometheus targets page and StreamForge Grafana dashboard from the observability setup.

## 4. DLQ investigation and replay

1. Inspect `orders.dlq` using your Kafka-compatible CLI or broker UI.
2. Capture event ID, schema version, failure reason, attempt history, and relevant correlation/order IDs. Avoid copying sensitive customer data into tickets.
3. Determine whether the failure is transient, a bad event, a schema mismatch, or a downstream dependency issue.
4. Fix the underlying cause before replaying.
5. Replay only a reviewed event using a controlled, auditable procedure that preserves the original event ID/idempotency semantics where required.
6. Verify the replayed order reaches its expected terminal state and that duplicate processing has not created side effects.

**No automatic DLQ replay command is provided here.** Do not blindly republish the entire DLQ. Use a separately reviewed replay tool/process and retain an audit record.

## 5. Observability checks

Start the observability overlay if present in the repository:

```bash
docker compose -f docker-compose.yml -f docker-compose.observability.yml up -d
```

Check:

- Prometheus: `http://localhost:9090`
- Grafana: `http://localhost:3000`
- API metrics: `http://localhost:8000/metrics`
- Worker metrics: confirm the worker exporter is listening on the configured port.

Review processed, duplicate, dead-lettered counters and processing-duration histogram. Confirm the dashboard metric names match the metrics actually exported by the running services. The Streamlit dashboard in this project is a simulated demo and must not be used as a live monitoring source.

## 6. Kubernetes deployment

Development Kustomize overlay:

```bash
kubectl apply -k k8s/overlays/dev
kubectl -n streamforge get pods,deployments,statefulsets,services
kubectl -n streamforge rollout status deployment/streamforge-api
kubectl -n streamforge rollout status deployment/streamforge-worker
```

Or install/upgrade with Helm:

```bash
helm upgrade --install streamforge charts/streamforge \
  --namespace streamforge --create-namespace
```

Before production use, configure a supported external highly available broker, real secrets, image pull access, persistent storage, TLS, and environment-specific policies. The bundled Redpanda is for local development only.

## 7. Rollback

Kubernetes Deployments:

```bash
kubectl -n streamforge rollout history deployment/streamforge-api
kubectl -n streamforge rollout undo deployment/streamforge-api
kubectl -n streamforge rollout undo deployment/streamforge-worker
```

Helm:

```bash
helm -n streamforge history streamforge
helm -n streamforge rollback streamforge <REVISION>
```

Compose: redeploy the previous known-good image tags or Git revision, then verify health and event processing. Do not delete broker volumes or SQLite data as part of a routine rollback.

## 8. Troubleshooting

| Symptom | Checks |
|---|---|
| API unavailable | `docker compose ps`, API logs, `/health`, port binding, environment/config |
| Worker not consuming | Worker logs, broker DNS/port, topic existence, bootstrap server, consumer configuration |
| Events accumulating | Consumer health, processing errors, downstream dependencies, lag metrics |
| DLQ increasing | Inspect failure reasons and event versions; fix cause before controlled replay |
| Duplicate side effects | Idempotency key/event ID handling and persistence availability |
| Prometheus target down | Exporter bind address/port, container network, scrape config, service lifecycle |
| K8s pod CrashLoopBackOff | `kubectl describe pod`, container logs, probes, resource limits, image pull errors |
| GHCR image pull denied | Verify package visibility and Kubernetes imagePullSecret configuration |

## Operational cautions

- Keep real credentials out of ConfigMaps, source control, logs, and issue reports.
- Preserve broker and idempotency state during troubleshooting.
- Verify current repository contracts and deployment names before running commands.
- The runbook does not claim that a production-grade replay, backup, restore, or failover mechanism exists.
