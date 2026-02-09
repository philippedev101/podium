"""Tests for core.container_engine — mocked Podman REST API + Distrobox CLI."""

import subprocess
import threading
from unittest.mock import MagicMock, patch

import pytest

from core.container_engine import ContainerEngine, run_in_thread
from core.exceptions import (
    ContainerAlreadyRunning,
    ContainerAlreadyStopped,
    ContainerCreationFailed,
    ContainerNotFound,
    DistroboxNotFound,
    IncompatibleDistroboxVersion,
    PackageInstallationFailed,
    PodiumError,
    PodmanServiceUnavailable,
)
from core.models import ContainerInfo, ContainerStats


@pytest.fixture
def engine():
    return ContainerEngine(socket_path="/tmp/test.sock")


# --- Podman availability ---


class TestCheckPodmanAvailable:
    def test_available(self, engine):
        with patch.object(engine, "_request", return_value=(200, {})):
            assert engine.check_podman_available() is True

    def test_unavailable_error(self, engine):
        with patch.object(engine, "_request", side_effect=PodmanServiceUnavailable("no")):
            assert engine.check_podman_available() is False

    def test_unavailable_bad_status(self, engine):
        with patch.object(engine, "_request", return_value=(500, {})):
            assert engine.check_podman_available() is False


# --- Container exists ---


class TestContainerExists:
    def test_exists(self, engine):
        with patch.object(engine, "_request", return_value=(200, {})):
            assert engine.container_exists("test") is True

    def test_not_exists(self, engine):
        with patch.object(engine, "_request", return_value=(404, {})):
            assert engine.container_exists("test") is False


# --- Container status ---


class TestGetContainerStatus:
    def test_success(self, engine):
        data = {
            "Id": "abc123",
            "State": {"Status": "running"},
            "ImageName": "ubuntu:24.04",
        }
        with patch.object(engine, "_request", return_value=(200, data)):
            info = engine.get_container_status("test")
        assert isinstance(info, ContainerInfo)
        assert info.id == "abc123"
        assert info.name == "test"
        assert info.status == "running"
        assert info.image == "ubuntu:24.04"

    def test_not_found(self, engine):
        with (
            patch.object(engine, "_request", return_value=(404, {})),
            pytest.raises(ContainerNotFound),
        ):
            engine.get_container_status("test")

    def test_other_error(self, engine):
        with (
            patch.object(engine, "_request", return_value=(500, "error")),
            pytest.raises(PodiumError),
        ):
            engine.get_container_status("test")


# --- Start container ---


class TestStartContainer:
    def test_success_200(self, engine):
        with patch.object(engine, "_request", return_value=(200, {})):
            engine.start_container("test")  # no exception

    def test_success_204(self, engine):
        with patch.object(engine, "_request", return_value=(204, {})):
            engine.start_container("test")

    def test_already_running(self, engine):
        with (
            patch.object(engine, "_request", return_value=(304, {})),
            pytest.raises(ContainerAlreadyRunning),
        ):
            engine.start_container("test")

    def test_not_found(self, engine):
        with (
            patch.object(engine, "_request", return_value=(404, {})),
            pytest.raises(ContainerNotFound),
        ):
            engine.start_container("test")

    def test_other_error(self, engine):
        with (
            patch.object(engine, "_request", return_value=(500, "bad")),
            pytest.raises(PodiumError),
        ):
            engine.start_container("test")


# --- Stop container ---


class TestStopContainer:
    def test_success_200(self, engine):
        with patch.object(engine, "_request", return_value=(200, {})):
            engine.stop_container("test")

    def test_success_204(self, engine):
        with patch.object(engine, "_request", return_value=(204, {})):
            engine.stop_container("test")

    def test_already_stopped(self, engine):
        with (
            patch.object(engine, "_request", return_value=(304, {})),
            pytest.raises(ContainerAlreadyStopped),
        ):
            engine.stop_container("test")

    def test_not_found(self, engine):
        with (
            patch.object(engine, "_request", return_value=(404, {})),
            pytest.raises(ContainerNotFound),
        ):
            engine.stop_container("test")

    def test_other_error(self, engine):
        with (
            patch.object(engine, "_request", return_value=(500, "bad")),
            pytest.raises(PodiumError),
        ):
            engine.stop_container("test")


# --- Delete container ---


class TestDeleteContainer:
    def test_success(self, engine):
        with patch.object(engine, "_request", return_value=(200, {})) as mock:
            engine.delete_container("test", force=True)
        # Check force param in URL
        mock.assert_called_once()
        call_args = mock.call_args
        assert "force=true" in call_args[0][1]

    def test_not_found(self, engine):
        with (
            patch.object(engine, "_request", return_value=(404, {})),
            pytest.raises(ContainerNotFound),
        ):
            engine.delete_container("test")

    def test_no_force(self, engine):
        with patch.object(engine, "_request", return_value=(200, {})) as mock:
            engine.delete_container("test", force=False)
        call_args = mock.call_args
        assert "force" not in call_args[0][1]


# --- Container stats ---


class TestGetContainerStats:
    def test_success(self, engine):
        data = {
            "Stats": [
                {
                    "CPU": 15.5,
                    "MemUsage": 1024,
                    "MemLimit": 4096,
                    "NetInput": 100,
                    "NetOutput": 200,
                }
            ]
        }
        with patch.object(engine, "_request", return_value=(200, data)):
            stats = engine.get_container_stats("test")
        assert isinstance(stats, ContainerStats)
        assert stats.cpu_percent == 15.5
        assert stats.mem_usage_bytes == 1024
        assert stats.net_input_bytes == 100

    def test_not_found(self, engine):
        with (
            patch.object(engine, "_request", return_value=(404, {})),
            pytest.raises(ContainerNotFound),
        ):
            engine.get_container_stats("test")

    def test_other_error(self, engine):
        with (
            patch.object(engine, "_request", return_value=(500, "bad")),
            pytest.raises(PodiumError),
        ):
            engine.get_container_stats("test")


# --- Exec in container ---


class TestExecInContainer:
    def test_success(self, engine):
        responses = [
            (201, {"Id": "exec123"}),  # create exec
            (200, "output text"),  # start exec
            (200, {"ExitCode": 0}),  # inspect exec
        ]
        call_count = [0]

        def mock_request(method, path, **kwargs):
            result = responses[call_count[0]]
            call_count[0] += 1
            return result

        with patch.object(engine, "_request", side_effect=mock_request):
            code, output = engine.exec_in_container("test", ["ls"])
        assert code == 0
        assert output == "output text"

    def test_container_not_found(self, engine):
        with (
            patch.object(engine, "_request", return_value=(404, {})),
            pytest.raises(ContainerNotFound),
        ):
            engine.exec_in_container("test", ["ls"])


# --- List managed containers ---


class TestListManagedContainers:
    def test_success(self, engine):
        data = [
            {
                "Id": "abc123",
                "Names": ["my-container"],
                "State": "running",
                "Image": "ubuntu:24.04",
            }
        ]
        with patch.object(engine, "_request", return_value=(200, data)):
            containers = engine.list_managed_containers()
        assert len(containers) == 1
        assert containers[0].name == "my-container"
        assert containers[0].status == "running"

    def test_empty(self, engine):
        with patch.object(engine, "_request", return_value=(200, [])):
            containers = engine.list_managed_containers()
        assert containers == []

    def test_error_returns_empty(self, engine):
        with patch.object(engine, "_request", return_value=(500, "error")):
            containers = engine.list_managed_containers()
        assert containers == []

    def test_no_names_uses_id_prefix(self, engine):
        data = [{"Id": "abcdef123456789", "Names": [], "State": "running", "Image": "ubuntu"}]
        with patch.object(engine, "_request", return_value=(200, data)):
            containers = engine.list_managed_containers()
        assert containers[0].name == "abcdef123456"


# --- Podman socket error ---


class TestPodmanSocketError:
    def test_request_socket_error(self, engine):
        with (
            patch("core.container_engine.UnixSocketHTTPConnection") as mock_conn,
            pytest.raises(PodmanServiceUnavailable),
        ):
            mock_conn.return_value.request.side_effect = OSError("socket gone")
            engine._request("GET", "/info")


# --- Distrobox version ---


class TestDistroboxVersion:
    def test_parse_version(self, engine):
        result = subprocess.CompletedProcess(
            args=[], returncode=0, stdout="distrobox: 1.7.2.1\n", stderr=""
        )
        with patch.object(engine, "_run_subprocess", return_value=result):
            version = engine.get_distrobox_version()
        assert version == "1.7.2.1"

    def test_version_failed(self, engine):
        result = subprocess.CompletedProcess(args=[], returncode=1, stdout="", stderr="not found")
        with (
            patch.object(engine, "_run_subprocess", return_value=result),
            pytest.raises(DistroboxNotFound),
        ):
            engine.get_distrobox_version()


# --- Distrobox availability check ---


class TestCheckDistroboxAvailable:
    def test_meets_minimum(self, engine):
        result = subprocess.CompletedProcess(
            args=[], returncode=0, stdout="distrobox: 1.7.2.1\n", stderr=""
        )
        with patch.object(engine, "_run_subprocess", return_value=result):
            version = engine.check_distrobox_available(min_version="1.4.0")
        assert version == "1.7.2.1"

    def test_too_old(self, engine):
        result = subprocess.CompletedProcess(
            args=[], returncode=0, stdout="distrobox: 1.2.0\n", stderr=""
        )
        with (
            patch.object(engine, "_run_subprocess", return_value=result),
            pytest.raises(IncompatibleDistroboxVersion),
        ):
            engine.check_distrobox_available(min_version="1.4.0")

    def test_exact_match(self, engine):
        result = subprocess.CompletedProcess(
            args=[], returncode=0, stdout="distrobox: 1.4.0\n", stderr=""
        )
        with patch.object(engine, "_run_subprocess", return_value=result):
            version = engine.check_distrobox_available(min_version="1.4.0")
        assert version == "1.4.0"


# --- Distrobox create ---


class TestCreateContainersFromConfig:
    def test_success(self, engine):
        result = subprocess.CompletedProcess(args=[], returncode=0, stdout="ok", stderr="")
        with patch.object(engine, "_run_subprocess", return_value=result) as mock:
            engine.create_containers_from_config("/path/to/config.ini")
        mock.assert_called_once_with(
            ["distrobox-assemble", "create", "--file", "/path/to/config.ini"]
        )

    def test_failure(self, engine):
        result = subprocess.CompletedProcess(
            args=[], returncode=1, stdout="", stderr="assemble failed"
        )
        with (
            patch.object(engine, "_run_subprocess", return_value=result),
            pytest.raises(ContainerCreationFailed),
        ):
            engine.create_containers_from_config("/bad.ini")


# --- Install / remove package ---


class TestInstallPackage:
    def test_apt_success(self, engine):
        with patch.object(engine, "exec_in_distrobox", return_value=(0, "ok")):
            engine.install_package("my-container", "vim", source="apt")

    def test_apt_failure(self, engine):
        with (
            patch.object(engine, "exec_in_distrobox", return_value=(1, "E: Not found")),
            pytest.raises(PackageInstallationFailed),
        ):
            engine.install_package("my-container", "badpkg", source="apt")

    def test_flatpak_source(self, engine):
        with patch.object(engine, "exec_in_distrobox", return_value=(0, "ok")) as mock:
            engine.install_package("my-container", "org.gimp.GIMP", source="flatpak")
        cmd = mock.call_args[0][1]
        assert "flatpak install" in cmd

    def test_default_source(self, engine):
        with patch.object(engine, "exec_in_distrobox", return_value=(0, "ok")) as mock:
            engine.install_package("my-container", "vim", source="snap")
        cmd = mock.call_args[0][1]
        assert "apt-get install" in cmd


class TestInstallPackageAppimage:
    def test_appimage_source_raises(self, engine):
        """AppImage source in install_package should raise with a helpful message."""
        with pytest.raises(PodiumError, match="install_appimage"):
            engine.install_package("my-container", "app", source="appimage")


class TestInstallAppimage:
    def test_success(self, engine):
        with (
            patch.object(engine, "exec_in_distrobox", return_value=(0, "ok")),
            patch.object(engine, "export_application"),
        ):
            engine.install_appimage("my-container", "https://example.com/app.AppImage", "myapp")

    def test_success_custom_icon(self, engine):
        with (
            patch.object(engine, "exec_in_distrobox", return_value=(0, "ok")) as mock_exec,
            patch.object(engine, "export_application"),
        ):
            engine.install_appimage(
                "my-container", "https://example.com/app.AppImage", "myapp", icon="myapp-icon"
            )
        script = mock_exec.call_args[0][1]
        assert "myapp-icon" in script

    def test_download_failure(self, engine):
        with (
            patch.object(engine, "exec_in_distrobox", return_value=(1, "curl: error")),
            pytest.raises(PackageInstallationFailed, match="AppImage"),
        ):
            engine.install_appimage("my-container", "https://bad.url/app.AppImage", "myapp")

    def test_script_structure(self, engine):
        """Verify the installation script contains expected commands."""
        with (
            patch.object(engine, "exec_in_distrobox", return_value=(0, "ok")) as mock_exec,
            patch.object(engine, "export_application"),
        ):
            engine.install_appimage("my-container", "https://example.com/a.AppImage", "testapp")
        script = mock_exec.call_args[0][1]
        assert "mkdir -p /opt/appimages" in script
        assert "curl -fSL" in script
        assert "chmod +x" in script
        assert "[Desktop Entry]" in script
        assert "testapp.AppImage" in script


class TestRemovePackage:
    def test_apt_success(self, engine):
        with patch.object(engine, "exec_in_distrobox", return_value=(0, "ok")):
            engine.remove_package("my-container", "vim", source="apt")

    def test_apt_failure_logs_warning(self, engine):
        with patch.object(engine, "exec_in_distrobox", return_value=(1, "error")):
            # Should not raise, just log warning
            engine.remove_package("my-container", "vim", source="apt")

    def test_flatpak_source(self, engine):
        with patch.object(engine, "exec_in_distrobox", return_value=(0, "ok")) as mock:
            engine.remove_package("my-container", "org.gimp.GIMP", source="flatpak")
        cmd = mock.call_args[0][1]
        assert "flatpak uninstall" in cmd

    def test_default_source(self, engine):
        with patch.object(engine, "exec_in_distrobox", return_value=(0, "ok")) as mock:
            engine.remove_package("my-container", "vim", source="snap")
        cmd = mock.call_args[0][1]
        assert "apt-get remove" in cmd


class TestReplaceContainersFromConfig:
    def test_success(self, engine):
        result = subprocess.CompletedProcess(args=[], returncode=0, stdout="ok", stderr="")
        with patch.object(engine, "_run_subprocess", return_value=result) as mock:
            engine.replace_containers_from_config("/path/to/config.ini")
        cmd = mock.call_args[0][0]
        assert "--replace" in cmd
        assert "--file" in cmd

    def test_failure(self, engine):
        result = subprocess.CompletedProcess(
            args=[], returncode=1, stdout="", stderr="replace failed"
        )
        with (
            patch.object(engine, "_run_subprocess", return_value=result),
            pytest.raises(ContainerCreationFailed),
        ):
            engine.replace_containers_from_config("/bad.ini")


# --- Export / unexport ---


class TestExportApplication:
    def test_export_success(self, engine):
        result = subprocess.CompletedProcess(args=[], returncode=0, stdout="", stderr="")
        with patch.object(engine, "_run_subprocess", return_value=result) as mock:
            engine.export_application("my-container", "vim")
        cmd = mock.call_args[0][0]
        assert "distrobox-enter" in cmd
        assert "distrobox-export" in cmd
        assert "--app" in cmd
        assert "vim" in cmd

    def test_export_failure(self, engine):
        result = subprocess.CompletedProcess(
            args=[], returncode=1, stdout="", stderr="export failed"
        )
        with (
            patch.object(engine, "_run_subprocess", return_value=result),
            pytest.raises(PodiumError),
        ):
            engine.export_application("my-container", "vim")

    def test_unexport_success(self, engine):
        result = subprocess.CompletedProcess(args=[], returncode=0, stdout="", stderr="")
        with patch.object(engine, "_run_subprocess", return_value=result) as mock:
            engine.unexport_application("my-container", "vim")
        cmd = mock.call_args[0][0]
        assert "--delete" in cmd

    def test_unexport_failure_logs_warning(self, engine):
        result = subprocess.CompletedProcess(
            args=[], returncode=1, stdout="", stderr="unexport failed"
        )
        with patch.object(engine, "_run_subprocess", return_value=result):
            # Should not raise, just log warning
            engine.unexport_application("my-container", "vim")


# --- _run_subprocess ---


# --- Exec in distrobox ---


class TestExecInDistrobox:
    def test_success(self, engine):
        result = subprocess.CompletedProcess(args=[], returncode=0, stdout="hello\n", stderr="")
        with patch.object(engine, "_run_subprocess", return_value=result):
            code, output = engine.exec_in_distrobox("my-container", "echo hello")
        assert code == 0
        assert output == "hello\n"

    def test_combines_stdout_stderr(self, engine):
        result = subprocess.CompletedProcess(args=[], returncode=1, stdout="out\n", stderr="err\n")
        with patch.object(engine, "_run_subprocess", return_value=result):
            code, output = engine.exec_in_distrobox("my-container", "bad")
        assert code == 1
        assert "out" in output
        assert "err" in output


# --- Additional edge cases ---


class TestRequestEdgeCases:
    def test_empty_response_body(self, engine):
        """Empty response returns empty dict."""
        with patch("core.container_engine.UnixSocketHTTPConnection") as mock_conn_cls:
            mock_conn = mock_conn_cls.return_value
            mock_response = MagicMock()
            mock_response.status = 200
            mock_response.read.return_value = b""
            mock_conn.getresponse.return_value = mock_response
            status, parsed = engine._request("GET", "/info")
        assert status == 200
        assert parsed == {}

    def test_non_json_response_body(self, engine):
        """Non-JSON response returns raw string."""
        with patch("core.container_engine.UnixSocketHTTPConnection") as mock_conn_cls:
            mock_conn = mock_conn_cls.return_value
            mock_response = MagicMock()
            mock_response.status = 200
            mock_response.read.return_value = b"not json at all"
            mock_conn.getresponse.return_value = mock_response
            status, parsed = engine._request("GET", "/info")
        assert status == 200
        assert parsed == "not json at all"


class TestDeleteContainerError:
    def test_delete_other_error(self, engine):
        with (
            patch.object(engine, "_request", return_value=(500, "error")),
            pytest.raises(PodiumError, match="Failed to delete"),
        ):
            engine.delete_container("test")


class TestExecInContainerError:
    def test_exec_create_non_201(self, engine):
        with (
            patch.object(engine, "_request", return_value=(500, "error")),
            pytest.raises(PodiumError, match="Failed to create exec"),
        ):
            engine.exec_in_container("test", ["ls"])


class TestGetContainerStatsEdge:
    def test_stats_as_list(self, engine):
        data = [
            {
                "CPU": 5.0,
                "MemUsage": 512,
                "MemLimit": 1024,
                "NetInput": 50,
                "NetOutput": 60,
            }
        ]
        with patch.object(engine, "_request", return_value=(200, data)):
            stats = engine.get_container_stats("test")
        assert stats.cpu_percent == 5.0

    def test_stats_non_dict_non_list(self, engine):
        with patch.object(engine, "_request", return_value=(200, "unexpected")):
            stats = engine.get_container_stats("test")
        # Should return defaults from empty dict
        assert stats.cpu_percent == 0.0


class TestDistroboxVersionEdge:
    def test_no_distrobox_line(self, engine):
        result = subprocess.CompletedProcess(
            args=[], returncode=0, stdout="some other output\n", stderr=""
        )
        with patch.object(engine, "_run_subprocess", return_value=result):
            version = engine.get_distrobox_version()
        assert version == "some other output"


class TestCheckDistroboxAvailablePadding:
    def test_short_version_padded(self, engine):
        """Version with fewer than 3 parts gets padded with zeros."""
        result = subprocess.CompletedProcess(
            args=[], returncode=0, stdout="distrobox: 2.0\n", stderr=""
        )
        with patch.object(engine, "_run_subprocess", return_value=result):
            version = engine.check_distrobox_available(min_version="1.4")
        assert version == "2.0"

    def test_min_version_padded(self, engine):
        """Min version with fewer than 3 parts gets padded."""
        result = subprocess.CompletedProcess(
            args=[], returncode=0, stdout="distrobox: 1.5.0\n", stderr=""
        )
        with patch.object(engine, "_run_subprocess", return_value=result):
            version = engine.check_distrobox_available(min_version="1.4")
        assert version == "1.5.0"


class TestRunSubprocess:
    def test_file_not_found_raises_distrobox_not_found(self, engine):
        with (
            patch("core.container_engine.subprocess.run", side_effect=FileNotFoundError),
            pytest.raises(DistroboxNotFound),
        ):
            engine._run_subprocess(["nonexistent-cmd"])

    def test_timeout_raises_podium_error(self, engine):
        with (
            patch(
                "core.container_engine.subprocess.run",
                side_effect=subprocess.TimeoutExpired(cmd="test", timeout=1),
            ),
            pytest.raises(PodiumError, match="timed out"),
        ):
            engine._run_subprocess(["slow-cmd"], timeout=1)


# --- run_in_thread ---


class TestRunInThread:
    def test_success_callback(self):
        results = []

        def callback(result, error):
            results.append((result, error))

        thread = run_in_thread(lambda: 42, callback=callback)
        thread.join(timeout=2)
        assert len(results) == 1
        assert results[0] == (42, None)

    def test_error_callback(self):
        results = []

        def callback(result, error):
            results.append((result, error))

        def failing():
            raise ValueError("boom")

        thread = run_in_thread(failing, callback=callback)
        thread.join(timeout=2)
        assert len(results) == 1
        assert results[0][0] is None
        assert isinstance(results[0][1], ValueError)

    def test_returns_thread(self):
        thread = run_in_thread(lambda: None)
        assert isinstance(thread, threading.Thread)
        assert thread.daemon is True
        thread.join(timeout=2)
