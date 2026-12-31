"""Worker Prometheus metrics and an optional lightweight HTTP exporter."""

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread

from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest

ORDERS_PROCESSED = Counter(
    "streamforge_worker_orders_processed_total",
    "Orders successfully processed by the worker.",
)
ORDERS_DUPLICATE = Counter(
    "streamforge_worker_orders_duplicate_total",
    "Duplicate orders skipped by worker idempotency checks.",
)
ORDERS_DEAD_LETTERED = Counter(
    "streamforge_worker_orders_dead_lettered_total",
    "Orders sent to the dead-letter queue.",
)
PROCESSING_DURATION = Histogram(
    "streamforge_worker_processing_duration_seconds",
    "Time spent processing an order.",
    buckets=(0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2.5, 5, 10),
)


def record_processed() -> None:
    ORDERS_PROCESSED.inc()


def record_duplicate() -> None:
    ORDERS_DUPLICATE.inc()


def record_dead_lettered() -> None:
    ORDERS_DEAD_LETTERED.inc()


def observe_processing_duration(seconds: float) -> None:
    PROCESSING_DURATION.observe(max(0.0, float(seconds)))


class _MetricsHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path != "/metrics":
            self.send_error(404)
            return
        body = generate_latest()
        self.send_response(200)
        self.send_header("Content-Type", CONTENT_TYPE_LATEST)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *_args):
        return  # Keep the exporter quiet; application logs are JSON.


def start_metrics_server(port: int = 9101, host: str = "0.0.0.0") -> Thread:
    """Start a daemon HTTP server exposing /metrics; returns its serving thread."""
    server = ThreadingHTTPServer((host, port), _MetricsHandler)
    thread = Thread(target=server.serve_forever, name="worker-metrics", daemon=True)
    thread.server = server
    thread.start()
    return thread
