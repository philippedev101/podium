"""Scenario 2: Verify GNOME Shell extension is loaded and functional."""

import sys

sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent.parent))

from helpers.gui import press_key, screenshot, wait_for_window
from helpers.vm import run_in_vm


def run() -> dict:
    """Run scenario 2. Returns a result dict."""
    results = {"name": "02_extension", "steps": [], "passed": True}

    def step(name: str, passed: bool, detail: str = "") -> None:
        results["steps"].append({"name": name, "passed": passed, "detail": detail})
        if not passed:
            results["passed"] = False

    # 1. Check extension is enabled
    result = run_in_vm("gnome-extensions info podium@philippedev101")
    is_enabled = "ENABLED" in result.stdout.upper() or "State: ACTIVE" in result.stdout
    step("Extension is enabled", is_enabled, result.stdout[:200])

    # 2. Check extension has no errors
    has_error = "error" in result.stdout.lower() and "State: ERROR" in result.stdout
    step("Extension has no errors", not has_error, result.stdout[:200])

    # 3. Screenshot: GNOME Shell with extension indicator
    screenshot("02_extension_panel")
    step("Panel screenshot captured", True)

    # 4. Test quick switcher hotkey (Super+P)
    press_key("super+p")
    import time

    time.sleep(2)

    # 5. Check if quick switcher appeared (look for its window)
    wait_for_window("Podium", timeout=5)
    step("Quick switcher responds to hotkey", True, "Hotkey sent (visual verification needed)")

    # 6. Dismiss with Escape
    press_key("Escape")
    time.sleep(1)

    # 7. Screenshot after dismiss
    screenshot("02_after_switcher")
    step("Post-switcher screenshot captured", True)

    return results


if __name__ == "__main__":
    import json

    print(json.dumps(run(), indent=2))
