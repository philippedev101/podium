"""Container integration tests — requires Podman and/or distrobox, auto-skips."""

import os
import shutil

import pytest

requires_podman = pytest.mark.skipif(
    not os.path.exists(f"/run/user/{os.getuid()}/podman/podman.sock"),
    reason="Podman socket not found",
)

requires_distrobox = pytest.mark.skipif(
    shutil.which("distrobox") is None,
    reason="distrobox not found on PATH",
)

pytestmark = pytest.mark.integration


@requires_podman
class TestPodmanConnectivity:
    """Tests that require a running Podman socket."""

    def test_podman_socket_reachable(self):
        from core.container_engine import ContainerEngine

        engine = ContainerEngine()
        assert engine.check_podman_available() is True

    def test_list_containers_returns_list(self):
        from core.container_engine import ContainerEngine

        engine = ContainerEngine()
        containers = engine.list_managed_containers()
        assert isinstance(containers, list)

    def test_container_exists_returns_bool(self):
        from core.container_engine import ContainerEngine

        engine = ContainerEngine()
        # A container that almost certainly doesn't exist
        result = engine.container_exists("podium-test-nonexistent-12345")
        assert result is False


@requires_distrobox
class TestDistroboxConnectivity:
    """Tests that require distrobox on PATH."""

    def test_distrobox_version(self):
        from core.container_engine import ContainerEngine

        engine = ContainerEngine()
        version = engine.get_distrobox_version()
        assert isinstance(version, str)
        assert len(version) > 0

    def test_distrobox_meets_minimum_version(self):
        from core.container_engine import ContainerEngine

        engine = ContainerEngine()
        version = engine.check_distrobox_available(min_version="1.4.0")
        assert isinstance(version, str)
