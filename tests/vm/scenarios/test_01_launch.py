"""Scenario 1: Launch Podium dashboard and verify basic operation."""

import sys
import time

sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent.parent))

from helpers.dbus_check import call_dbus_method, wait_for_service
from helpers.gui import screenshot, wait_for_window
from helpers.vm import run_in_vm


def run() -> dict:
    """Run scenario 1. Returns a result dict with pass/fail and details."""
    results = {"name": "01_launch", "steps": [], "passed": True}

    def step(name: str, passed: bool, detail: str = "") -> None:
        results["steps"].append({"name": name, "passed": passed, "detail": detail})
        if not passed:
            results["passed"] = False

    # 1. Launch Podium dashboard in background
    run_in_vm(
        "cd /home/vagrant/podium && "
        "DISPLAY=:0 nohup .venv/bin/python -m dashboard.main &>/tmp/podium-dashboard.log &"
    )
    time.sleep(3)

    # 2. Wait for Podium window
    found = wait_for_window("Podium", timeout=15)
    step("Dashboard window appears", found)

    # 3. Verify D-Bus service is registered
    available = wait_for_service(timeout=10)
    step("D-Bus service registered", available)

    # 4. Call GetPlays — should return empty list initially
    if available:
        output = call_dbus_method("GetPlays")
        step("GetPlays returns response", bool(output), output[:200])
    else:
        step("GetPlays returns response", False, "D-Bus service not available")

    # 5. Screenshot: initial dashboard state
    screenshot("01_initial_dashboard")
    step("Screenshot captured", True)

    # 6. Create a scene via CLI
    result = run_in_vm(
        "cd /home/vagrant/podium && "
        ".venv/bin/python -m cli.main scene create test-scene --image ubuntu:24.04"
    )
    step("CLI scene create succeeds", result.returncode == 0, result.stderr[:200])

    # 7. Verify scene exists via D-Bus
    time.sleep(2)
    output = call_dbus_method("GetSceneStatus", "test-scene")
    step("Scene visible via D-Bus", "stopped" in output.lower() or "string" in output, output[:200])

    # 8. Screenshot: dashboard with scene listed
    screenshot("01_scene_created")
    step("Final screenshot captured", True)

    return results


if __name__ == "__main__":
    import json

    print(json.dumps(run(), indent=2))
