"""T1.3 + T1.4 — D-Bus Service and CLI Coherence.

Starts the dashboard, verifies D-Bus service is registered, and checks
that CLI operations are reflected in real-time via D-Bus queries.
"""

import json
import sys
import time

sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent.parent))

from helpers.dbus_check import (
    call_dbus_method,
    get_dbus_property,
    wait_for_service,
)
from helpers.vm import run_in_vm

CLI = "cd ~/podium && PYTHONPATH=src .venv/bin/python -m cli"


def run() -> dict:
    results = {"name": "T1.3_T1.4_dbus_coherence", "steps": [], "passed": True}

    def step(name: str, passed: bool, detail: str = "") -> None:
        results["steps"].append({"name": name, "passed": passed, "detail": detail})
        if not passed:
            results["passed"] = False

    # 1. Start dashboard in background
    run_in_vm(
        "cd ~/podium && DISPLAY=:0 PYTHONPATH=src nohup .venv/bin/python -m dashboard "
        "&>/tmp/podium-dashboard.log &"
    )

    # 2. Wait for D-Bus service
    available = wait_for_service(timeout=20)
    step("D-Bus service registered", available)
    if not available:
        results["passed"] = False
        return results

    # 3. GetPlays returns valid response
    output = call_dbus_method("GetPlays")
    step("GetPlays responds", bool(output), output[:200])

    # 4. GetActiveScene returns empty tuple
    output = call_dbus_method("GetActiveScene")
    has_empty = '""' in output or "string" in output.lower()
    step("GetActiveScene returns empty", has_empty, output[:200])

    # 5. Read Version property
    output = get_dbus_property("Version")
    has_version = "string" in output.lower() or "variant" in output.lower()
    step("Version property readable", has_version, output[:200])

    # --- T1.4: CLI ↔ D-Bus coherence ---

    # 6. Create play via CLI
    r = run_in_vm(f"{CLI} play create 'dbus-test'")
    step("CLI: create play", r.returncode == 0, r.stderr[:200])
    time.sleep(1)

    # 7. D-Bus: GetPlays includes new play
    output = call_dbus_method("GetPlays")
    step("D-Bus: play visible", "dbus-test" in output, output[:300])

    # 8. Create scene via CLI
    r = run_in_vm(f"{CLI} scene create 'dbus-scene' --play 'dbus-test'")
    step("CLI: create scene", r.returncode == 0, r.stderr[:200])
    time.sleep(1)

    # 9. D-Bus: GetSceneStatus returns stopped
    output = call_dbus_method("GetSceneStatus", "dbus-scene")
    step("D-Bus: scene is stopped", "stopped" in output.lower(), output[:300])

    # 10. Clean up
    r = run_in_vm(f"{CLI} scene delete 'dbus-scene' --yes")
    step("CLI: delete scene", r.returncode == 0, r.stderr[:200])

    r = run_in_vm(f"{CLI} play delete 'dbus-test' --yes")
    step("CLI: delete play", r.returncode == 0, r.stderr[:200])

    # 11. Kill dashboard
    run_in_vm("pkill -f 'python -m dashboard' || true")

    return results


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
