"""Podman REST API and Distrobox CLI interface."""

import http.client
import json
import os
import socket
import subprocess
import threading
from collections.abc import Callable

from core.exceptions import (
    ContainerAlreadyRunning,
    ContainerAlreadyStopped,
    ContainerCreationFailed,
    ContainerNotFound,
    DistroboxNotFound,
    IncompatibleDistroboxVersion,
    PodiumError,
    PodmanServiceUnavailable,
)
from core.log_config import get_logger
from core.models import ContainerInfo, ContainerStats

log = get_logger("container_engine")


class UnixSocketHTTPConnection(http.client.HTTPConnection):
    """HTTPConnection subclass that connects via a Unix domain socket."""

    def __init__(self, socket_path: str, timeout: int = 30) -> None:
        super().__init__("localhost", timeout=timeout)
        self._socket_path = socket_path

    def connect(self) -> None:
        self.sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.sock.settimeout(self.timeout)
        self.sock.connect(self._socket_path)


def run_in_thread(
    func: Callable[..., object], *args: object, callback: Callable[..., object] | None = None
) -> threading.Thread:
    """Run a blocking function on a daemon thread. Calls callback(result, error) when done."""

    def wrapper() -> None:
        try:
            result = func(*args)
            if callback:
                callback(result, None)
        except Exception as e:
            if callback:
                callback(None, e)

    thread = threading.Thread(target=wrapper, daemon=True)
    thread.start()
    return thread


class ContainerEngine:
    """Interface to Podman REST API and Distrobox CLI."""

    API_VERSION = "v4.0.0"

    def __init__(self, socket_path: str | None = None) -> None:
        self._socket_path = socket_path or os.path.join(
            "/run/user", str(os.getuid()), "podman", "podman.sock"
        )

    # --- Low-level Podman REST helpers ---

    def _request(
        self, method: str, path: str, body: dict | None = None, timeout: int = 30
    ) -> tuple[int, dict | list | str]:
        """Send an HTTP request to the Podman socket. Returns (status_code, parsed_body)."""
        url = f"/{self.API_VERSION}/libpod{path}"
        headers = {"Content-Type": "application/json"}
        encoded_body = json.dumps(body).encode() if body else None

        try:
            conn = UnixSocketHTTPConnection(self._socket_path, timeout=timeout)
            conn.request(method, url, body=encoded_body, headers=headers)
            response = conn.getresponse()
            status = response.status
            raw = response.read().decode()
            conn.close()
        except (OSError, ConnectionError) as e:
            raise PodmanServiceUnavailable(
                f"Cannot connect to Podman socket at {self._socket_path}: {e}"
            ) from e

        if raw:
            try:
                parsed = json.loads(raw)
            except json.JSONDecodeError:
                parsed = raw
        else:
            parsed = {}

        return status, parsed

    # --- Podman REST API methods ---

    def check_podman_available(self) -> bool:
        """Check if the Podman socket is reachable."""
        try:
            status, _ = self._request("GET", "/info")
            return status == 200
        except PodmanServiceUnavailable:
            return False

    def container_exists(self, name: str) -> bool:
        """Check if a container exists by name."""
        status, _ = self._request("GET", f"/containers/{name}/json")
        return status == 200

    def get_container_status(self, name: str) -> ContainerInfo:
        """Get detailed container info."""
        status, data = self._request("GET", f"/containers/{name}/json")
        if status == 404:
            raise ContainerNotFound(f"Container '{name}' not found")
        if status != 200:
            raise PodiumError(f"Failed to inspect container '{name}': {data}")
        assert isinstance(data, dict)
        state = data.get("State", {})
        return ContainerInfo(
            id=data.get("Id", ""),
            name=name,
            status=state.get("Status", "unknown"),
            image=data.get("ImageName", data.get("Image", "")),
        )

    def start_container(self, name: str) -> None:
        """Start a container by name."""
        status, data = self._request("POST", f"/containers/{name}/start")
        if status == 304:
            raise ContainerAlreadyRunning(f"Container '{name}' is already running")
        if status == 404:
            raise ContainerNotFound(f"Container '{name}' not found")
        if status not in (200, 204):
            raise PodiumError(f"Failed to start container '{name}': {data}")
        log.info("Started container '%s'", name)

    def stop_container(self, name: str, timeout: int = 10) -> None:
        """Stop a container with a graceful timeout."""
        status, data = self._request(
            "POST", f"/containers/{name}/stop?timeout={timeout}", timeout=timeout + 15
        )
        if status == 304:
            raise ContainerAlreadyStopped(f"Container '{name}' is already stopped")
        if status == 404:
            raise ContainerNotFound(f"Container '{name}' not found")
        if status not in (200, 204):
            raise PodiumError(f"Failed to stop container '{name}': {data}")
        log.info("Stopped container '%s'", name)

    def delete_container(self, name: str, force: bool = True) -> None:
        """Delete a container."""
        params = "?force=true" if force else ""
        status, data = self._request("DELETE", f"/containers/{name}{params}")
        if status == 404:
            raise ContainerNotFound(f"Container '{name}' not found")
        if status not in (200, 204):
            raise PodiumError(f"Failed to delete container '{name}': {data}")
        log.info("Deleted container '%s'", name)

    def get_container_stats(self, name: str) -> ContainerStats:
        """Get resource usage for a running container."""
        status, data = self._request("GET", f"/containers/{name}/stats?stream=false")
        if status == 404:
            raise ContainerNotFound(f"Container '{name}' not found")
        if status != 200:
            raise PodiumError(f"Failed to get stats for '{name}': {data}")

        if isinstance(data, dict):
            stats = data.get("Stats", [data])
        elif isinstance(data, list):
            stats = data
        else:
            stats = [{}]
        entry: dict = stats[0] if stats else {}

        return ContainerStats(
            cpu_percent=entry.get("CPU", 0.0),
            mem_usage_bytes=entry.get("MemUsage", 0),
            mem_limit_bytes=entry.get("MemLimit", 0),
            net_input_bytes=entry.get("NetInput", 0),
            net_output_bytes=entry.get("NetOutput", 0),
        )

    def exec_in_container(self, name: str, command: list[str]) -> tuple[int, str]:
        """Execute a command in a running container. Returns (exit_code, output)."""
        # Create exec instance
        exec_body = {
            "AttachStdout": True,
            "AttachStderr": True,
            "Cmd": command,
        }
        status, data = self._request("POST", f"/containers/{name}/exec", body=exec_body)
        if status == 404:
            raise ContainerNotFound(f"Container '{name}' not found")
        if status != 201:
            raise PodiumError(f"Failed to create exec in '{name}': {data}")

        assert isinstance(data, dict)
        exec_id = data.get("Id", "")

        # Start exec instance
        start_body = {"Detach": False}
        status, output = self._request(
            "POST", f"/exec/{exec_id}/start", body=start_body, timeout=300
        )

        # Get exit code
        _inspect_status, inspect_data = self._request("GET", f"/exec/{exec_id}/json")
        exit_code = inspect_data.get("ExitCode", -1) if isinstance(inspect_data, dict) else -1

        output_str = output if isinstance(output, str) else json.dumps(output)
        return exit_code, output_str

    def list_managed_containers(self) -> list[ContainerInfo]:
        """List containers with the managed-by=podium label."""
        status, data = self._request(
            "GET", '/containers/json?filters={"label":["managed-by=podium"]}'
        )
        if status != 200:
            log.warning("Failed to list containers: %s", data)
            return []

        containers = []
        for entry in data if isinstance(data, list) else []:
            names = entry.get("Names", [])
            name = names[0] if names else entry.get("Id", "")[:12]
            containers.append(
                ContainerInfo(
                    id=entry.get("Id", ""),
                    name=name,
                    status=entry.get("State", "unknown"),
                    image=entry.get("Image", ""),
                )
            )
        return containers

    # --- Distrobox CLI methods ---

    def _run_subprocess(
        self, command: list[str], timeout: int = 300
    ) -> subprocess.CompletedProcess:
        """Run a subprocess command and return the result."""
        log.debug("Running command: %s", " ".join(command))
        try:
            result = subprocess.run(
                command,
                capture_output=True,
                text=True,
                timeout=timeout,
            )
            return result
        except FileNotFoundError as e:
            raise DistroboxNotFound(f"Command not found: {command[0]}") from e
        except subprocess.TimeoutExpired as e:
            raise PodiumError(f"Command timed out: {' '.join(command)}") from e

    def get_distrobox_version(self) -> str:
        """Get the installed distrobox version string."""
        result = self._run_subprocess(["distrobox", "version"])
        if result.returncode != 0:
            raise DistroboxNotFound(f"distrobox version failed: {result.stderr}")
        # Parse version from output (e.g., "distrobox: 1.7.2.1")
        for line in result.stdout.splitlines():
            if "distrobox:" in line.lower():
                return line.split(":")[-1].strip()
        return result.stdout.strip()

    def check_distrobox_available(self, min_version: str = "1.4.0") -> str:
        """Check that distrobox is installed and meets minimum version. Returns version."""
        version = self.get_distrobox_version()
        version_parts = [int(x) for x in version.split(".")[:3]]
        min_parts = [int(x) for x in min_version.split(".")[:3]]

        # Pad shorter lists with zeros
        while len(version_parts) < 3:
            version_parts.append(0)
        while len(min_parts) < 3:
            min_parts.append(0)

        if version_parts < min_parts:
            raise IncompatibleDistroboxVersion(
                f"distrobox {version} is older than required {min_version}"
            )
        return version

    def create_containers_from_config(self, ini_path: str) -> None:
        """Run distrobox-assemble to create/update containers from an INI file."""
        result = self._run_subprocess(["distrobox-assemble", "create", "--file", ini_path])
        if result.returncode != 0:
            raise ContainerCreationFailed(f"distrobox-assemble failed: {result.stderr}")
        log.info("Created containers from %s", ini_path)

    def exec_in_distrobox(self, container_name: str, command: str) -> tuple[int, str]:
        """Execute a command inside a distrobox container. Returns (exit_code, output)."""
        result = self._run_subprocess(
            ["distrobox-enter", container_name, "--", "sh", "-c", command]
        )
        output = result.stdout + result.stderr
        return result.returncode, output

    def install_package(self, container_name: str, package_name: str, source: str = "apt") -> None:
        """Install a package inside a running container via distrobox-enter.

        Raises PackageInstallationFailed on non-zero exit code.
        """
        from core.exceptions import PackageInstallationFailed

        if source == "appimage":
            raise PodiumError(
                "AppImage installation requires a URL. Use install_appimage() instead."
            )
        elif source == "apt":
            cmd = f"sudo apt-get update -qq && sudo apt-get install -y {package_name}"
        elif source == "flatpak":
            cmd = f"flatpak install -y flathub {package_name}"
        else:
            cmd = f"sudo apt-get install -y {package_name}"

        exit_code, output = self.exec_in_distrobox(container_name, cmd)
        if exit_code != 0:
            raise PackageInstallationFailed(
                f"Failed to install '{package_name}' in '{container_name}': {output}"
            )
        log.info("Installed package '%s' in container '%s'", package_name, container_name)

    def remove_package(self, container_name: str, package_name: str, source: str = "apt") -> None:
        """Remove a package from a running container via distrobox-enter."""
        if source == "apt":
            cmd = f"sudo apt-get remove -y {package_name}"
        elif source == "flatpak":
            cmd = f"flatpak uninstall -y {package_name}"
        else:
            cmd = f"sudo apt-get remove -y {package_name}"

        exit_code, output = self.exec_in_distrobox(container_name, cmd)
        if exit_code != 0:
            log.warning("Failed to remove '%s' from '%s': %s", package_name, container_name, output)
        else:
            log.info("Removed package '%s' from container '%s'", package_name, container_name)

    def replace_containers_from_config(self, ini_path: str) -> None:
        """Run distrobox-assemble with --replace to rebuild containers from an INI file."""
        result = self._run_subprocess(
            ["distrobox-assemble", "create", "--file", ini_path, "--replace"]
        )
        if result.returncode != 0:
            raise ContainerCreationFailed(f"distrobox-assemble --replace failed: {result.stderr}")
        log.info("Replaced containers from %s", ini_path)

    def export_application(self, container_name: str, app_name: str) -> None:
        """Export a .desktop file from a distrobox container to the host."""
        result = self._run_subprocess(
            ["distrobox-enter", container_name, "--", "distrobox-export", "--app", app_name]
        )
        if result.returncode != 0:
            raise PodiumError(
                f"Failed to export app '{app_name}' from '{container_name}': {result.stderr}"
            )
        log.info("Exported app '%s' from container '%s'", app_name, container_name)

    def install_appimage(
        self, container_name: str, url: str, app_name: str, icon: str = ""
    ) -> None:
        """Install an AppImage in a container.

        Downloads the AppImage, makes it executable, creates a .desktop file,
        and exports it via distrobox-export.
        """
        from core.exceptions import PackageInstallationFailed

        install_dir = "/opt/appimages"
        appimage_path = f"{install_dir}/{app_name}.AppImage"
        desktop_path = f"/usr/share/applications/{app_name}.desktop"
        icon_name = icon or "application-x-executable"

        # Build installation script
        script = (
            f"sudo mkdir -p {install_dir}"
            f" && curl -fSL -o {appimage_path} '{url}'"
            f" && sudo chmod +x {appimage_path}"
            f" && sudo tee {desktop_path} > /dev/null << 'DESKTOPEOF'\n"
            f"[Desktop Entry]\n"
            f"Type=Application\n"
            f"Name={app_name}\n"
            f"Exec={appimage_path}\n"
            f"Icon={icon_name}\n"
            f"Terminal=false\n"
            f"Categories=Utility;\n"
            f"DESKTOPEOF"
        )

        exit_code, output = self.exec_in_distrobox(container_name, script)
        if exit_code != 0:
            raise PackageInstallationFailed(
                f"Failed to install AppImage '{app_name}' in '{container_name}': {output}"
            )

        # Export the .desktop file to the host
        self.export_application(container_name, app_name)
        log.info("Installed AppImage '%s' in container '%s'", app_name, container_name)

    def unexport_application(self, container_name: str, app_name: str) -> None:
        """Remove an exported .desktop file from the host."""
        result = self._run_subprocess(
            [
                "distrobox-enter",
                container_name,
                "--",
                "distrobox-export",
                "--app",
                app_name,
                "--delete",
            ]
        )
        if result.returncode != 0:
            log.warning(
                "Failed to unexport app '%s' from '%s': %s", app_name, container_name, result.stderr
            )
