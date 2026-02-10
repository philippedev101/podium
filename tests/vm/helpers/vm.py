"""VM lifecycle management via QEMU (user-mode, no root needed).

Uses Ubuntu cloud images with cloud-init for automatic provisioning.
SSH port-forwarded to localhost:2222 for host access.
"""

import subprocess
import time
from pathlib import Path

VM_DIR = Path(__file__).parent.parent
VM_NAME = "podium-test"
CLOUD_IMAGE_URL = "https://cloud-images.ubuntu.com/noble/current/noble-server-cloudimg-amd64.img"
CLOUD_IMAGE_PATH = VM_DIR / "noble-server-cloudimg-amd64.img"
VM_DISK_PATH = VM_DIR / "podium-test.qcow2"
PID_FILE = VM_DIR / "qemu.pid"
DISK_SIZE_GB = 20

# SSH key for passwordless access to the VM
SSH_KEY_PATH = VM_DIR / "vm_key"
SSH_USER = "podium"
SSH_PORT = 2222  # host-forwarded port


def _run(cmd: list[str], check: bool = True, **kwargs) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, capture_output=True, text=True, check=check, **kwargs)


def _ssh_cmd_parts() -> list[str]:
    """Base SSH command parts."""
    return [
        "ssh",
        "-o",
        "StrictHostKeyChecking=no",
        "-o",
        "UserKnownHostsFile=/dev/null",
        "-o",
        "LogLevel=ERROR",
        "-i",
        str(SSH_KEY_PATH),
        "-p",
        str(SSH_PORT),
        f"{SSH_USER}@localhost",
    ]


def generate_ssh_key() -> None:
    """Generate an SSH key pair for VM access (if not present)."""
    if SSH_KEY_PATH.exists():
        return
    _run(["ssh-keygen", "-t", "ed25519", "-f", str(SSH_KEY_PATH), "-N", "", "-q"])


def download_cloud_image() -> None:
    """Download Ubuntu cloud image if not cached."""
    if CLOUD_IMAGE_PATH.exists():
        return
    print("Downloading Ubuntu 24.04 cloud image...")
    _run(["curl", "-L", "-o", str(CLOUD_IMAGE_PATH), CLOUD_IMAGE_URL])


def _write_cloud_init() -> tuple[Path, Path]:
    """Write cloud-init user-data and meta-data files. Returns (user_data, meta_data) paths."""
    pub_key = SSH_KEY_PATH.with_suffix(".pub").read_text().strip()

    user_data = VM_DIR / "cloud-init-user-data.yaml"
    user_data.write_text(f"""\
#cloud-config
hostname: {VM_NAME}
users:
  - name: {SSH_USER}
    sudo: ALL=(ALL) NOPASSWD:ALL
    shell: /bin/bash
    ssh_authorized_keys:
      - {pub_key}
package_update: true
packages:
  - gnome-shell
  - gnome-session
  - gdm3
  - podman
  - distrobox
  - xdotool
  - scrot
  - xdg-utils
  - dbus-x11
  - python3
  - python3-pip
  - python3-gi
  - gir1.2-gtk-4.0
  - gir1.2-adw-1
  - libglib2.0-dev-bin
  - rsync
  - openssh-server
runcmd:
  - systemctl set-default graphical.target
  - loginctl enable-linger {SSH_USER}
  - |
    mkdir -p /etc/gdm3
    cat > /etc/gdm3/custom.conf <<'EOF'
    [daemon]
    AutomaticLoginEnable=True
    AutomaticLogin={SSH_USER}
    EOF
""")

    meta_data = VM_DIR / "cloud-init-meta-data.yaml"
    meta_data.write_text(f"instance-id: {VM_NAME}\nlocal-hostname: {VM_NAME}\n")

    return user_data, meta_data


def create_vm() -> None:
    """Create and boot the test VM with cloud-init provisioning."""
    generate_ssh_key()
    download_cloud_image()
    user_data, meta_data = _write_cloud_init()

    # Create a working copy of the cloud image
    if VM_DISK_PATH.exists():
        VM_DISK_PATH.unlink()
    _run(
        [
            "qemu-img",
            "create",
            "-f",
            "qcow2",
            "-b",
            str(CLOUD_IMAGE_PATH),
            "-F",
            "qcow2",
            str(VM_DISK_PATH),
            f"{DISK_SIZE_GB}G",
        ]
    )

    # Create cloud-init ISO
    ci_iso = VM_DIR / "cloud-init.iso"
    _run(
        [
            "cloud-localds",
            str(ci_iso),
            str(user_data),
            str(meta_data),
        ],
        check=False,
    )

    # If cloud-localds not available, use genisoimage
    if not ci_iso.exists():
        _run(
            [
                "genisoimage",
                "-output",
                str(ci_iso),
                "-volid",
                "cidata",
                "-joliet",
                "-rock",
                str(user_data),
                str(meta_data),
            ],
            check=False,
        )

    # If neither tool available, try mkisofs
    if not ci_iso.exists():
        _run(
            [
                "mkisofs",
                "-output",
                str(ci_iso),
                "-volid",
                "cidata",
                "-joliet",
                "-rock",
                str(user_data),
                str(meta_data),
            ]
        )

    # Launch VM with QEMU directly (user-mode, no root needed)
    _run(
        [
            "qemu-system-x86_64",
            "-enable-kvm",
            "-m",
            "4096",
            "-smp",
            "2",
            "-drive",
            f"file={VM_DISK_PATH},format=qcow2,if=virtio",
            "-cdrom",
            str(ci_iso),
            "-netdev",
            f"user,id=net0,hostfwd=tcp::{SSH_PORT}-:22",
            "-device",
            "virtio-net-pci,netdev=net0",
            "-pidfile",
            str(PID_FILE),
            "-display",
            "none",
            "-serial",
            "null",
            "-daemonize",
        ]
    )


def destroy_vm() -> None:
    """Kill the QEMU process and clean up disk images."""
    if PID_FILE.exists():
        try:
            pid = int(PID_FILE.read_text().strip())
            _run(["kill", str(pid)], check=False)
        except (ValueError, OSError):
            pass
    for f in [
        VM_DISK_PATH,
        PID_FILE,
        VM_DIR / "cloud-init.iso",
        VM_DIR / "cloud-init-user-data.yaml",
        VM_DIR / "cloud-init-meta-data.yaml",
    ]:
        if f.exists():
            f.unlink()


def is_vm_running() -> bool:
    """Check if the QEMU process is running."""
    if not PID_FILE.exists():
        return False
    try:
        pid = int(PID_FILE.read_text().strip())
        _run(["kill", "-0", str(pid)])
        return True
    except (ValueError, subprocess.CalledProcessError, OSError):
        return False


def wait_for_ssh(timeout: int = 300) -> bool:
    """Wait until SSH is available in the VM."""
    deadline = time.time() + timeout
    while time.time() < deadline:
        result = run_in_vm("echo ready", timeout=10)
        if result.returncode == 0 and "ready" in result.stdout:
            return True
        time.sleep(5)
    return False


def run_in_vm(cmd: str, timeout: int = 120) -> subprocess.CompletedProcess:
    """Execute a command inside the VM via SSH."""
    return subprocess.run(
        [*_ssh_cmd_parts(), cmd],
        capture_output=True,
        text=True,
        timeout=timeout,
        check=False,
    )


def copy_to_vm(local_path: str, remote_path: str) -> None:
    """Copy a file/dir to the VM via rsync over SSH."""
    _run(
        [
            "rsync",
            "-az",
            "--delete",
            "-e",
            (
                f"ssh -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null "
                f"-o LogLevel=ERROR -i {SSH_KEY_PATH} -p {SSH_PORT}"
            ),
            "--exclude",
            ".git",
            "--exclude",
            "__pycache__",
            "--exclude",
            ".venv",
            "--exclude",
            "node_modules",
            "--exclude",
            ".mypy_cache",
            local_path + "/",
            f"{SSH_USER}@localhost:{remote_path}/",
        ]
    )


def copy_from_vm(remote_path: str, local_path: Path) -> None:
    """Copy a file from the VM to the host via scp."""
    _run(
        [
            "scp",
            "-o",
            "StrictHostKeyChecking=no",
            "-o",
            "UserKnownHostsFile=/dev/null",
            "-o",
            "LogLevel=ERROR",
            "-i",
            str(SSH_KEY_PATH),
            "-P",
            str(SSH_PORT),
            f"{SSH_USER}@localhost:{remote_path}",
            str(local_path),
        ],
        check=False,
    )
