"""T1.5 — Container Lifecycle.

Creates a scene, starts/stops it, verifies Podman container exists,
runs exec inside it, and cleans up.
"""

import json
import sys
import time

sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent.parent))

from helpers.vm import run_in_vm

CLI = "cd ~/podium && PYTHONPATH=src .venv/bin/python -m cli"


def _poll_state(scene_name: str, target: str, timeout: int = 60) -> bool:
    """Poll scene status until it reaches target state or timeout."""
    deadline = time.time() + timeout
    while time.time() < deadline:
        r = run_in_vm(f"{CLI} scene status '{scene_name}' --json")
        try:
            status = json.loads(r.stdout)
            if status.get("state") == target:
                return True
        except (json.JSONDecodeError, KeyError):
            pass
        time.sleep(3)
    return False


def run() -> dict:
    results = {"name": "T1.5_containers", "steps": [], "passed": True}

    def step(name: str, passed: bool, detail: str = "") -> None:
        results["steps"].append({"name": name, "passed": passed, "detail": detail})
        if not passed:
            results["passed"] = False

    # 1. Create scene
    r = run_in_vm(f"{CLI} scene create 'container-test' --image ubuntu:24.04")
    step("Create scene", r.returncode == 0, r.stderr[:200])

    # 2. Start scene
    r = run_in_vm(f"{CLI} scene start 'container-test'")
    step("Start scene command", r.returncode == 0, r.stderr[:200])

    # 3. Poll until running
    running = _poll_state("container-test", "running", timeout=90)
    step("Scene reaches running state", running)

    if running:
        # 4. Verify podman container exists
        r = run_in_vm("podman ps --format '{{.Names}}'")
        step("Container visible in podman", "container-test" in r.stdout, r.stdout[:200])

        # 5. Exec inside container
        r = run_in_vm(f"{CLI} scene exec 'container-test' -- echo hello-from-container")
        step(
            "Exec in container",
            r.returncode == 0 and "hello-from-container" in r.stdout,
            r.stdout[:200],
        )

    # 6. Stop scene
    r = run_in_vm(f"{CLI} scene stop 'container-test'")
    step("Stop scene command", r.returncode == 0, r.stderr[:200])

    # 7. Poll until stopped
    stopped = _poll_state("container-test", "stopped", timeout=30)
    step("Scene returns to stopped", stopped)

    # 8. Container should be gone from running list
    r = run_in_vm("podman ps --format '{{.Names}}'")
    step("Container not in podman ps", "container-test" not in r.stdout, r.stdout[:200])

    # 9. Clean up
    r = run_in_vm(f"{CLI} scene delete 'container-test' --delete-container --yes")
    step("Delete scene + container", r.returncode == 0, r.stderr[:200])

    return results


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
