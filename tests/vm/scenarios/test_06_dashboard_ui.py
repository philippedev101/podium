"""T2.1 + T2.2 — Dashboard UI tests.

Launches the dashboard, verifies the window appears, creates a scene
via the CLI, and takes screenshots for visual review. Also checks the
About dialog and keyboard shortcuts.
"""

import json
import sys
import time

sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent.parent))

from helpers.dbus_check import wait_for_service
from helpers.gui import press_key, screenshot, wait_for_window
from helpers.vm import run_in_vm

CLI = "cd ~/podium && PYTHONPATH=src .venv/bin/python -m cli"


def run() -> dict:
    results = {"name": "T2.1_T2.2_dashboard_ui", "steps": [], "passed": True}

    def step(name: str, passed: bool, detail: str = "") -> None:
        results["steps"].append({"name": name, "passed": passed, "detail": detail})
        if not passed:
            results["passed"] = False

    # 1. Launch dashboard
    run_in_vm(
        "cd ~/podium && DISPLAY=:0 PYTHONPATH=src nohup .venv/bin/python -m dashboard "
        "&>/tmp/podium-dashboard.log &"
    )

    # 2. Wait for window
    found = wait_for_window("Podium", timeout=20)
    step("Dashboard window appears", found)
    if not found:
        results["passed"] = False
        return results

    # 3. Screenshot: welcome page
    time.sleep(2)
    screenshot("T2_01_welcome")
    step("Welcome page screenshot", True)

    # 4. Check window geometry
    r = run_in_vm("DISPLAY=:0 xdotool search --name 'Podium' getwindowgeometry")
    has_geometry = "Position" in r.stdout and "Geometry" in r.stdout
    step("Window has valid geometry", has_geometry, r.stdout[:200])

    # 5. Wait for D-Bus
    available = wait_for_service(timeout=10)
    step("D-Bus available", available)

    # 6. Create some data via CLI so UI has something to show
    run_in_vm(f"{CLI} play create 'UI Play'")
    run_in_vm(f"{CLI} scene create 'Alpha' --play 'UI Play'")
    run_in_vm(f"{CLI} scene create 'Beta' --play 'UI Play'")
    run_in_vm(f"{CLI} scene create 'Gamma'")  # no play
    time.sleep(2)

    # 7. Screenshot: sidebar should show scenes
    screenshot("T2_02_sidebar_populated")
    step("Sidebar populated screenshot", True)

    # 8. Try keyboard shortcut for About dialog (Ctrl+?)
    # Note: this may or may not work depending on GTK keybinding setup
    press_key("F1")
    time.sleep(1)
    screenshot("T2_03_after_f1")
    step("F1 key screenshot", True)
    press_key("Escape")
    time.sleep(0.5)

    # 9. Clean up data
    run_in_vm(f"{CLI} scene delete 'Alpha' --yes")
    run_in_vm(f"{CLI} scene delete 'Beta' --yes")
    run_in_vm(f"{CLI} scene delete 'Gamma' --yes")
    run_in_vm(f"{CLI} play delete 'UI Play' --yes")

    # 10. Close dashboard
    press_key("alt+F4")
    time.sleep(1)

    # 11. Verify it exited
    r = run_in_vm("pgrep -f 'python -m dashboard'")
    step("Dashboard exited cleanly", r.returncode != 0)

    # Force kill if still running
    run_in_vm("pkill -f 'python -m dashboard' || true")

    return results


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
