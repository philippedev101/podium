"""D-Bus verification helpers (runs inside the VM)."""

from .vm import run_in_vm

_BUS_NAME = "io.github.philippedev101.Podium"
_OBJECT_PATH = "/io/github/philippedev101/Podium"
_INTERFACE = "io.github.philippedev101.Podium"


def call_dbus_method(method: str, *args: str) -> str:
    """Call a D-Bus method on the Podium service and return the raw output."""
    arg_parts = ""
    for arg in args:
        arg_parts += f" string:'{arg}'"
    cmd = (
        f"dbus-send --session --print-reply --dest={_BUS_NAME} "
        f"{_OBJECT_PATH} {_INTERFACE}.{method}{arg_parts}"
    )
    result = run_in_vm(cmd)
    return result.stdout


def get_dbus_property(prop: str) -> str:
    """Read a D-Bus property from the Podium service."""
    cmd = (
        f"dbus-send --session --print-reply --dest={_BUS_NAME} "
        f"{_OBJECT_PATH} org.freedesktop.DBus.Properties.Get "
        f"string:'{_INTERFACE}' string:'{prop}'"
    )
    result = run_in_vm(cmd)
    return result.stdout


def is_service_registered() -> bool:
    """Check if the Podium D-Bus service is registered on the session bus."""
    result = run_in_vm(
        f"dbus-send --session --print-reply --dest=org.freedesktop.DBus "
        f"/org/freedesktop/DBus org.freedesktop.DBus.NameHasOwner "
        f"string:'{_BUS_NAME}'"
    )
    return "boolean true" in result.stdout


def wait_for_service(timeout: int = 15) -> bool:
    """Wait for the Podium D-Bus service to become available."""
    import time

    deadline = time.time() + timeout
    while time.time() < deadline:
        if is_service_registered():
            return True
        time.sleep(1)
    return False
