"""VM lifecycle management via Vagrant."""

import subprocess
from pathlib import Path

VM_DIR = Path(__file__).parent.parent


def _run(cmd: list[str], check: bool = True) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, cwd=VM_DIR, capture_output=True, text=True, check=check)


def create_vm() -> None:
    """Boot and provision the VM (vagrant up)."""
    _run(["vagrant", "up"])


def destroy_vm() -> None:
    """Destroy the VM (vagrant destroy -f)."""
    _run(["vagrant", "destroy", "-f"], check=False)


def reboot_vm() -> None:
    """Reboot the VM to apply provisioning changes."""
    _run(["vagrant", "reload"])


def is_vm_running() -> bool:
    """Check if the VM is running."""
    result = _run(["vagrant", "status", "--machine-readable"], check=False)
    return "state,running" in result.stdout


def run_in_vm(cmd: str, timeout: int = 120) -> subprocess.CompletedProcess:
    """Execute a command inside the VM via vagrant ssh."""
    return subprocess.run(
        ["vagrant", "ssh", "-c", cmd],
        cwd=VM_DIR,
        capture_output=True,
        text=True,
        timeout=timeout,
        check=False,
    )


def copy_from_vm(remote_path: str, local_path: Path) -> None:
    """Copy a file from the VM to the host using vagrant scp."""
    _run(["vagrant", "scp", f":{remote_path}", str(local_path)], check=False)
