import json
import unittest
from pathlib import Path

from services.worker import metrics
from shared.logging_config import JsonFormatter

ROOT = Path(__file__).resolve().parents[1]


class ObservabilityTests(unittest.TestCase):
    def test_logging_formatter_emits_json(self):
        record = __import__("logging").LogRecord(
            "streamforge.test", 20, __file__, 12, "order accepted", (), None
        )
        record.order_id = "ord-123"
        parsed = json.loads(JsonFormatter().format(record))
        self.assertEqual(parsed["message"], "order accepted")
        self.assertEqual(parsed["order_id"], "ord-123")
        self.assertEqual(parsed["level"], "INFO")

    def test_worker_metrics_increment(self):
        before = metrics.ORDERS_PROCESSED._value.get()
        metrics.record_processed()
        self.assertEqual(metrics.ORDERS_PROCESSED._value.get(), before + 1)

        before_dup = metrics.ORDERS_DUPLICATE._value.get()
        metrics.record_duplicate()
        self.assertEqual(metrics.ORDERS_DUPLICATE._value.get(), before_dup + 1)

        before_dlq = metrics.ORDERS_DEAD_LETTERED._value.get()
        metrics.record_dead_lettered()
        self.assertEqual(metrics.ORDERS_DEAD_LETTERED._value.get(), before_dlq + 1)

        metrics.observe_processing_duration(0.125)
        self.assertGreater(metrics.PROCESSING_DURATION._sum.get(), 0)

    def test_dashboard_is_valid_json(self):
        dashboard = json.loads((ROOT / "observability/grafana-dashboard.json").read_text())
        self.assertEqual(dashboard["uid"], "streamforge-overview")
        self.assertGreaterEqual(len(dashboard["panels"]), 4)

    def test_alert_rules_yaml_has_expected_structure(self):
        # Minimal structural check intentionally avoids adding PyYAML as a dependency.
        content = (ROOT / "observability/alert_rules.yml").read_text()
        self.assertIn("groups:", content)
        self.assertIn("rules:", content)
        for alert in (
            "StreamForgeDLQGrowth",
            "StreamForgePublishFailures",
            "StreamForgeWorkerDown",
        ):
            self.assertIn(f"alert: {alert}", content)
        self.assertIn("expr:", content)


if __name__ == "__main__":
    unittest.main()
