"""T1.1 — CLI Scene Lifecycle.

Exercises the full CRUD lifecycle via CLI: create play, create scene, inspect,
clone, add app, set env, delete. All verified via exit codes and JSON output.
"""

import json
import sys

sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent.parent))

from helpers.vm import run_in_vm

CLI = "cd ~/podium && PYTHONPATH=src .venv/bin/python -m cli"


def run() -> dict:
    results = {"name": "T1.1_cli_lifecycle", "steps": [], "passed": True}

    def step(name: str, passed: bool, detail: str = "") -> None:
        results["steps"].append({"name": name, "passed": passed, "detail": detail})
        if not passed:
            results["passed"] = False

    # 1. Create play
    r = run_in_vm(f"{CLI} play create 'test-play'")
    step("Create play", r.returncode == 0, r.stderr[:200])

    # 2. Create scene in play
    r = run_in_vm(f"{CLI} scene create 'web-dev' --play 'test-play' --image ubuntu:24.04")
    step("Create scene", r.returncode == 0, r.stderr[:200])

    # 3. List scenes (JSON) — verify scene present
    r = run_in_vm(f"{CLI} scene list --json")
    step("List scenes returns JSON", r.returncode == 0, r.stderr[:200])
    try:
        scenes = json.loads(r.stdout)
        found = any(s["name"] == "web-dev" for s in scenes)
        step("Scene 'web-dev' in list", found, r.stdout[:200])
    except (json.JSONDecodeError, KeyError) as e:
        step("Scene 'web-dev' in list", False, str(e))

    # 4. Scene status (JSON)
    r = run_in_vm(f"{CLI} scene status 'web-dev' --json")
    step("Scene status returns JSON", r.returncode == 0, r.stderr[:200])
    try:
        status = json.loads(r.stdout)
        step(
            "Status has expected fields",
            all(k in status for k in ["name", "state", "image"]),
            str(list(status.keys()))[:200],
        )
        step("State is stopped", status.get("state") == "stopped", status.get("state", ""))
    except (json.JSONDecodeError, KeyError) as e:
        step("Status has expected fields", False, str(e))
        step("State is stopped", False, str(e))

    # 5. Clone scene
    r = run_in_vm(f"{CLI} scene clone 'web-dev' 'web-dev-copy'")
    step("Clone scene", r.returncode == 0, r.stderr[:200])

    r = run_in_vm(f"{CLI} scene list --json")
    try:
        scenes = json.loads(r.stdout)
        step("Two scenes exist after clone", len(scenes) == 2, f"count={len(scenes)}")
    except (json.JSONDecodeError, KeyError) as e:
        step("Two scenes exist after clone", False, str(e))

    # 6. Add app
    r = run_in_vm(f"{CLI} scene add-app 'web-dev' --name firefox")
    step("Add app to scene", r.returncode == 0, r.stderr[:200])

    # 7. Set env var
    r = run_in_vm(f"{CLI} scene set-env 'web-dev' --key DISPLAY --value ':0'")
    step("Set env variable", r.returncode == 0, r.stderr[:200])

    # 8. Verify app and env in status
    r = run_in_vm(f"{CLI} scene status 'web-dev' --json")
    try:
        status = json.loads(r.stdout)
        apps = status.get("applications", [])
        has_firefox = any(a.get("id") == "firefox" for a in apps)
        step("Firefox in apps list", has_firefox, str(apps)[:200])
        env = status.get("environment_variables", {})
        step("DISPLAY in env vars", env.get("DISPLAY") == ":0", str(env)[:200])
    except (json.JSONDecodeError, KeyError) as e:
        step("Firefox in apps list", False, str(e))
        step("DISPLAY in env vars", False, str(e))

    # 9. Delete clone
    r = run_in_vm(f"{CLI} scene delete 'web-dev-copy' --yes")
    step("Delete cloned scene", r.returncode == 0, r.stderr[:200])

    # 10. Delete original
    r = run_in_vm(f"{CLI} scene delete 'web-dev' --yes")
    step("Delete original scene", r.returncode == 0, r.stderr[:200])

    # 11. Delete play
    r = run_in_vm(f"{CLI} play delete 'test-play' --yes")
    step("Delete play", r.returncode == 0, r.stderr[:200])

    # 12. Verify empty
    r = run_in_vm(f"{CLI} scene list --json")
    try:
        scenes = json.loads(r.stdout)
        step("No scenes remain", len(scenes) == 0, f"count={len(scenes)}")
    except (json.JSONDecodeError, KeyError) as e:
        step("No scenes remain", False, str(e))

    return results


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
