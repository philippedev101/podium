"""T1.6 — Error Handling.

Verifies the CLI returns proper exit codes and messages for invalid operations.
"""

import json
import sys

sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent.parent))

from helpers.vm import run_in_vm

CLI = "cd ~/podium && PYTHONPATH=src .venv/bin/python -m cli"


def run() -> dict:
    results = {"name": "T1.6_errors", "steps": [], "passed": True}

    def step(name: str, passed: bool, detail: str = "") -> None:
        results["steps"].append({"name": name, "passed": passed, "detail": detail})
        if not passed:
            results["passed"] = False

    # 1. Status of nonexistent scene → error
    r = run_in_vm(f"{CLI} scene status 'nonexistent'")
    step("Status nonexistent → exit 1", r.returncode != 0, f"rc={r.returncode}")

    # 2. Start nonexistent scene → error
    r = run_in_vm(f"{CLI} scene start 'nonexistent'")
    step("Start nonexistent → exit 1", r.returncode != 0, f"rc={r.returncode}")

    # 3. Create scene, try duplicate name
    run_in_vm(f"{CLI} scene create 'dup-test'")
    r = run_in_vm(f"{CLI} scene create 'dup-test'")
    step("Duplicate name → error", r.returncode != 0, r.stderr[:200])

    # 4. Exec on stopped scene → error
    r = run_in_vm(f"{CLI} scene exec 'dup-test' -- date")
    step("Exec on stopped → exit 1", r.returncode != 0, f"rc={r.returncode}")

    # 5. Unset nonexistent env var → error
    r = run_in_vm(f"{CLI} scene unset-env 'dup-test' --key NONEXISTENT")
    step("Unset missing env → exit 1", r.returncode != 0, f"rc={r.returncode}")

    # 6. Version command works
    r = run_in_vm(f"{CLI} version")
    step("Version command succeeds", r.returncode == 0, r.stdout[:100])

    # 7. Help command works
    r = run_in_vm(f"{CLI} --help")
    step("Help command succeeds", r.returncode == 0, r.stdout[:100])

    # Clean up
    run_in_vm(f"{CLI} scene delete 'dup-test' --yes")

    return results


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
