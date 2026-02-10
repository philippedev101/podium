"""Scenario 3: Full create → launch → stop → delete lifecycle."""

import sys
import time

sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent.parent))

from helpers.dbus_check import call_dbus_method, wait_for_service
from helpers.gui import screenshot
from helpers.vm import run_in_vm

SCENE_NAME = "lifecycle-test"
PLAY_NAME = "dev-play"


def run() -> dict:
    """Run scenario 3. Returns a result dict."""
    results = {"name": "03_full_cycle", "steps": [], "passed": True}

    def step(name: str, passed: bool, detail: str = "") -> None:
        results["steps"].append({"name": name, "passed": passed, "detail": detail})
        if not passed:
            results["passed"] = False

    # Ensure D-Bus service is available
    if not wait_for_service(timeout=10):
        step("D-Bus service available", False)
        results["passed"] = False
        return results
    step("D-Bus service available", True)

    # 1. Create a play via CLI
    result = run_in_vm(
        f"cd /home/vagrant/podium && .venv/bin/python -m cli.main play create '{PLAY_NAME}'"
    )
    step("Create play via CLI", result.returncode == 0, result.stderr[:200])

    # 2. Create a scene via CLI
    result = run_in_vm(
        f"cd /home/vagrant/podium && "
        f".venv/bin/python -m cli.main scene create '{SCENE_NAME}' "
        f"--play '{PLAY_NAME}' --image ubuntu:24.04"
    )
    step("Create scene via CLI", result.returncode == 0, result.stderr[:200])
    time.sleep(2)
    screenshot("03_scene_created")

    # 3. Check scene status is stopped
    output = call_dbus_method("GetSceneStatus", SCENE_NAME)
    is_stopped = "stopped" in output.lower()
    step("Scene starts as stopped", is_stopped, output[:200])

    # 4. Launch the scene via D-Bus
    call_dbus_method("LaunchScene", SCENE_NAME)
    time.sleep(5)

    # 5. Poll for RUNNING state
    running = False
    for _ in range(12):
        output = call_dbus_method("GetSceneStatus", SCENE_NAME)
        if "running" in output.lower():
            running = True
            break
        time.sleep(5)
    step("Scene transitions to running", running, output[:200])
    screenshot("03_scene_running")

    # 6. Verify container exists via podman
    result = run_in_vm(f"podman ps --filter name={SCENE_NAME} --format '{{{{.Names}}}}'")
    container_exists = SCENE_NAME in result.stdout
    step("Podman container exists", container_exists, result.stdout[:200])

    # 7. Stop the scene via D-Bus
    call_dbus_method("StopScene", SCENE_NAME)
    time.sleep(5)

    # 8. Poll for STOPPED state
    stopped = False
    for _ in range(6):
        output = call_dbus_method("GetSceneStatus", SCENE_NAME)
        if "stopped" in output.lower():
            stopped = True
            break
        time.sleep(5)
    step("Scene transitions back to stopped", stopped, output[:200])
    screenshot("03_scene_stopped")

    # 9. Delete the scene via CLI
    result = run_in_vm(
        f"cd /home/vagrant/podium && .venv/bin/python -m cli.main scene delete '{SCENE_NAME}' --yes"
    )
    step("Delete scene via CLI", result.returncode == 0, result.stderr[:200])

    # 10. Verify scene is gone
    time.sleep(2)
    output = call_dbus_method("GetSceneStatus", SCENE_NAME)
    is_gone = "error" in output.lower() or "not found" in output.lower() or not output.strip()
    step("Scene no longer exists", is_gone, output[:200])

    # 11. Delete play
    result = run_in_vm(
        f"cd /home/vagrant/podium && .venv/bin/python -m cli.main play delete '{PLAY_NAME}' --yes"
    )
    step("Delete play via CLI", result.returncode == 0, result.stderr[:200])

    screenshot("03_cleanup_complete")
    step("Final screenshot captured", True)

    return results


if __name__ == "__main__":
    import json

    print(json.dumps(run(), indent=2))
