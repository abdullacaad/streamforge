"""Tests for the dashboard's pure simulated data layer; Streamlit is not imported."""

import unittest

from services.dashboard import data


class DashboardDataTests(unittest.TestCase):
    def test_topics_all_and_environment_filter(self):
        all_topics = data.get_topics()
        dev_topics = data.get_topics("dev")
        self.assertGreater(len(all_topics), len(dev_topics))
        self.assertTrue(dev_topics)
        self.assertTrue(all(row["environment"] == "dev" for row in dev_topics))
        self.assertTrue(
            all(
                {"topic", "throughput_per_min", "lag", "status"} <= row.keys() for row in all_topics
            )
        )

    def test_funnel_has_expected_order_and_nonincreasing_counts(self):
        funnel = data.get_order_funnel("prod")
        self.assertEqual(
            [row["stage"] for row in funnel], ["created", "payment", "inventory", "completed"]
        )
        counts = [row["orders"] for row in funnel]
        self.assertTrue(all(a >= b for a, b in zip(counts, counts[1:], strict=False)))

    def test_funnel_all_is_sum_of_environments(self):
        all_counts = data.get_order_funnel("all")
        per_env = [data.get_order_funnel(env) for env in data.ENVIRONMENTS]
        for i, row in enumerate(all_counts):
            self.assertEqual(row["orders"], sum(env[i]["orders"] for env in per_env))

    def test_dlq_filters(self):
        prod_open = data.get_dlq_entries("prod", "investigating")
        self.assertEqual(len(prod_open), 1)
        self.assertEqual(prod_open[0]["environment"], "prod")
        self.assertEqual(prod_open[0]["status"], "investigating")
        self.assertIn("first_seen", prod_open[0])

    def test_worker_health_environment_filter(self):
        workers = data.get_worker_health("prod")
        self.assertEqual(len(workers), 2)
        self.assertTrue(all(w["environment"] == "prod" for w in workers))

    def test_generic_filter_does_not_mutate_input(self):
        source = [
            {"environment": "dev", "status": "healthy", "value": 1},
            {"environment": "prod", "status": "degraded", "value": 2},
        ]
        result = data.filter_rows(source, environment="prod", status="degraded")
        self.assertEqual(result, [source[1]])
        self.assertIsNot(result[0], source[1])
        self.assertEqual(len(source), 2)

    def test_data_is_explicitly_simulated_in_module_docstring(self):
        self.assertIn("simulated", data.__doc__.lower())
        self.assertIn("NOT collected", data.__doc__)


if __name__ == "__main__":
    unittest.main()
