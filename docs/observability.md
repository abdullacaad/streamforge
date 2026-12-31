# StreamForge observability (Step 4)

## Run

From the repository root, after adding these files:

```bash
docker compose -f docker-compose.yml -f docker-compose.observability.yml up --build
```

- Prometheus: http://localhost:9090
- Grafana: http://localhost:3000 (initial local credentials: `admin` / `admin`; change them before sharing the instance)
- API metrics: http://localhost:8000/metrics
- Worker metrics target: `worker:9101/metrics`

The Prometheus configuration scrapes the existing API endpoint and the worker exporter. The overlay exposes port 9101 to the Compose network; it does not alter the worker command or entrypoint.

## Worker instrumentation hook-up

The worker exporter is provided in `services/worker/metrics.py`. The existing worker process must explicitly start it (for example, call `start_metrics_server()` during worker startup) and call `record_processed()`, `record_duplicate()`, `record_dead_lettered()`, and `observe_processing_duration(seconds)` at the corresponding outcome points. This package intentionally does not modify or assume the contents of existing worker files. Until those calls are wired into the worker, its counters will remain at zero and Prometheus may report the worker target as down.

Use `configure_logging()` from `shared.logging_config` at service startup to switch standard Python logging to one-JSON-object-per-line output.

## What to check

1. In Prometheus **Status → Targets**, confirm `streamforge-api` and `streamforge-worker` are `UP`.
2. Query `streamforge_worker_orders_processed_total`, `streamforge_worker_orders_duplicate_total`, and `streamforge_worker_orders_dead_lettered_total`.
3. Inspect `streamforge_worker_processing_duration_seconds` and its `_bucket`, `_sum`, and `_count` series.
4. Open Grafana and add/configure a Prometheus data source pointing to `http://prometheus:9090`; import `observability/grafana-dashboard.json`.
5. Review alert rules for DLQ growth, publish failures, and worker scrape failure.

## Honest limits

- This is additive scaffolding, not a completed instrumentation integration. Existing API/worker code was not changed.
- The dashboard's accepted-orders panel expects `streamforge_orders_accepted_total` from the API. Verify the API's actual metric name; rename the query if it differs.
- The publish-failure alert expects `streamforge_publish_failures_total`. That metric is not created by these new files; it must already be exported or be added to the producer/API instrumentation.
- The YAML test performs a minimal text/structure check, not a full YAML parse, because PyYAML is not an allowed dependency here.
- The dashboard JSON is valid JSON, but datasource provisioning and dashboard auto-import are not configured; add the Prometheus data source and import the dashboard in Grafana.
- Container image tags are pinned, but this overlay has not been exercised against the user's existing Compose file in this environment.
