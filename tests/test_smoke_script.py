"""Runs scripts/smoke.sh against stub curl/docker commands (no Docker needed)."""

import os
import subprocess
from pathlib import Path

import pytest

SCRIPT = Path(__file__).parents[1] / "scripts" / "smoke.sh"


@pytest.mark.parametrize(
    ("completed_key", "code", "text"),
    [("abc", 0, "SMOKE PASSED"), ("other", 1, "SMOKE FAILED: no order.completed")],
)
def test_smoke_script(tmp_path, completed_key, code, text):
    stubs = {
        "curl": """echo '{"order_id":"abc","event_id":"e"}'""",
        "docker": f"echo {completed_key}",
    }
    for name, body in stubs.items():
        stub = tmp_path / name
        stub.write_text(f"#!/bin/sh\n{body}\n")
        stub.chmod(0o755)
    env = os.environ | {"PATH": f"{tmp_path}:{os.environ['PATH']}", "SMOKE_TIMEOUT": "1"}
    result = subprocess.run(["bash", str(SCRIPT)], env=env, capture_output=True, text=True)
    assert result.returncode == code
    assert text in result.stdout + result.stderr
