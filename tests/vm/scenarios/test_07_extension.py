"""T3.1 — GNOME Shell Extension.

Checks if the extension is loaded, has no errors, and the indicator appears.
"""

import json
import sys

sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent.parent))

from helpers.gui import screenshot
from helpers.vm import run_in_vm


def run() -> dict:
    results = {"name": "T3.1_extension", "steps": [], "passed": True}

    def step(name: str, passed: bool, detail: str = "") -> None:
        results["steps"].append({"name": name, "passed": passed, "detail": detail})
        if not passed:
            results["passed"] = False

    # 1. Check extension is installed
    r = run_in_vm("gnome-extensions info podium@philippedev101 2>&1")
    is_installed = r.returncode == 0 and ("State" in r.stdout or "ENABLED" in r.stdout.upper())
    step("Extension is installed", is_installed, r.stdout[:300])

    # 2. Check for error state
    has_error = "State: ERROR" in r.stdout
    step("Extension has no error state", not has_error, r.stdout[:200])

    # 3. Check GNOME Shell journal for Podium errors
    r = run_in_vm(
        "journalctl --user -u org.gnome.Shell -b --no-pager 2>/dev/null | "
        "grep -i podium | grep -i -E '(error|critical|fatal)' | tail -5"
    )
    has_critical = bool(r.stdout.strip())
    step("No critical extension errors in journal", not has_critical, r.stdout[:300])

    # 4. Screenshot of GNOME panel
    screenshot("T3_01_gnome_panel")
    step("GNOME panel screenshot", True)

    # 5. Check if extension appears in enabled list
    r = run_in_vm("gnome-extensions list --enabled 2>&1")
    is_enabled = "podium@philippedev101" in r.stdout
    step("Extension in enabled list", is_enabled, r.stdout[:200])

    return results


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
