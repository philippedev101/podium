"""T1.2 — CLI Import/Export Roundtrip.

Creates a fully configured scene, exports to YAML, deletes, reimports,
and verifies all configuration survives the roundtrip.
"""

import json
import sys

sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent.parent))

from helpers.vm import run_in_vm

CLI = "cd ~/podium && PYTHONPATH=src .venv/bin/python -m cli"


def run() -> dict:
    results = {"name": "T1.2_import_export", "steps": [], "passed": True}

    def step(name: str, passed: bool, detail: str = "") -> None:
        results["steps"].append({"name": name, "passed": passed, "detail": detail})
        if not passed:
            results["passed"] = False

    # 1. Create a fully configured scene
    r = run_in_vm(f"{CLI} scene create 'export-test' --image debian:12")
    step("Create scene", r.returncode == 0, r.stderr[:200])

    r = run_in_vm(f"{CLI} scene add-app 'export-test' --name firefox")
    step("Add firefox", r.returncode == 0, r.stderr[:200])

    r = run_in_vm(f"{CLI} scene add-app 'export-test' --name git")
    step("Add git", r.returncode == 0, r.stderr[:200])

    r = run_in_vm(f"{CLI} scene set-env 'export-test' --key EDITOR --value vim")
    step("Set EDITOR env", r.returncode == 0, r.stderr[:200])

    # 2. Capture original state
    r = run_in_vm(f"{CLI} scene status 'export-test' --json")
    try:
        original = json.loads(r.stdout)
        step("Get original status", True)
    except (json.JSONDecodeError, KeyError) as e:
        step("Get original status", False, str(e))
        original = {}

    # 3. Export
    r = run_in_vm(f"{CLI} scene export 'export-test' --output /tmp/export-test.yml")
    step("Export to YAML", r.returncode == 0, r.stderr[:200])

    r = run_in_vm("test -f /tmp/export-test.yml && echo exists")
    step("YAML file exists", "exists" in r.stdout)

    # 4. Delete original
    r = run_in_vm(f"{CLI} scene delete 'export-test' --yes")
    step("Delete original", r.returncode == 0, r.stderr[:200])

    # 5. Reimport
    r = run_in_vm(f"{CLI} scene import /tmp/export-test.yml")
    step("Import from YAML", r.returncode == 0, r.stderr[:200])

    # 6. Verify reimported scene matches original
    r = run_in_vm(f"{CLI} scene status 'export-test' --json")
    try:
        reimported = json.loads(r.stdout)
        step("Get reimported status", True)

        # Compare key fields
        step(
            "Name matches",
            reimported.get("name") == original.get("name"),
            f"{reimported.get('name')} vs {original.get('name')}",
        )
        step(
            "Image matches",
            reimported.get("image") == original.get("image"),
            f"{reimported.get('image')} vs {original.get('image')}",
        )

        orig_apps = {a["id"] for a in original.get("applications", [])}
        new_apps = {a["id"] for a in reimported.get("applications", [])}
        step("Apps match", orig_apps == new_apps, f"{orig_apps} vs {new_apps}")

        orig_env = original.get("environment_variables", {})
        new_env = reimported.get("environment_variables", {})
        step("Env vars match", orig_env == new_env, f"{orig_env} vs {new_env}")
    except (json.JSONDecodeError, KeyError) as e:
        step("Get reimported status", False, str(e))

    # 7. Clean up
    run_in_vm(f"{CLI} scene delete 'export-test' --yes")
    run_in_vm("rm -f /tmp/export-test.yml")

    return results


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
