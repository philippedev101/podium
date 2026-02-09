"""Shared fixtures and skip markers for integration tests."""

import os
import shutil

import pytest


def _podman_socket_path() -> str:
    uid = os.getuid()
    return f"/run/user/{uid}/podman/podman.sock"


requires_podman = pytest.mark.skipif(
    not os.path.exists(_podman_socket_path()),
    reason=f"Podman socket not found at {_podman_socket_path()}",
)

requires_distrobox = pytest.mark.skipif(
    shutil.which("distrobox") is None,
    reason="distrobox not found on PATH",
)

requires_dbus = pytest.mark.skipif(
    not os.environ.get("DBUS_SESSION_BUS_ADDRESS"),
    reason="DBUS_SESSION_BUS_ADDRESS not set",
)
