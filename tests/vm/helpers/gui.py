"""GUI interaction helpers via xdotool (runs inside the VM)."""

import time
from pathlib import Path

from .vm import run_in_vm

SCREENSHOT_DIR = Path(__file__).parent.parent / "screenshots"


def click(x: int, y: int) -> None:
    """Click at screen coordinates."""
    run_in_vm(f"DISPLAY=:0 xdotool mousemove {x} {y} click 1")


def type_text(text: str) -> None:
    """Type text via xdotool."""
    run_in_vm(f"DISPLAY=:0 xdotool type --delay 50 '{text}'")


def press_key(key: str) -> None:
    """Press a key combination (e.g. 'super+p', 'Return', 'Escape')."""
    run_in_vm(f"DISPLAY=:0 xdotool key {key}")


def screenshot(name: str) -> Path:
    """Take a screenshot inside the VM and copy it to the host."""
    SCREENSHOT_DIR.mkdir(parents=True, exist_ok=True)
    remote_path = f"/tmp/podium-screenshot-{name}.png"
    run_in_vm(f"DISPLAY=:0 scrot {remote_path}")
    local_path = SCREENSHOT_DIR / f"{name}.png"
    from .vm import copy_from_vm

    copy_from_vm(remote_path, local_path)
    return local_path


def wait_for_window(title: str, timeout: int = 10) -> bool:
    """Wait for a window with the given title to appear."""
    deadline = time.time() + timeout
    while time.time() < deadline:
        result = run_in_vm(f"DISPLAY=:0 xdotool search --name '{title}'")
        if result.returncode == 0 and result.stdout.strip():
            return True
        time.sleep(1)
    return False


def find_window(title: str) -> int | None:
    """Find a window by title. Returns the window ID or None."""
    result = run_in_vm(f"DISPLAY=:0 xdotool search --name '{title}'")
    if result.returncode == 0 and result.stdout.strip():
        return int(result.stdout.strip().splitlines()[0])
    return None


def focus_window(window_id: int) -> None:
    """Bring a window to focus."""
    run_in_vm(f"DISPLAY=:0 xdotool windowactivate {window_id}")
