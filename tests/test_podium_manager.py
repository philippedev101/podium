"""Tests for core.podium_manager — event bus, launch/stop, startup, watcher integration."""

import os
import threading
import time
from unittest.mock import MagicMock, patch

import pytest

from core.container_engine import ContainerEngine
from core.exceptions import (
    ContainerAlreadyStopped,
    IncompatibleDistroboxVersion,
    PodiumError,
    PodmanServiceUnavailable,
)
from core.models import ContainerInfo, SceneState
from core.podium_manager import EventType, PodiumManager


@pytest.fixture
def manager(tmp_config_dir):
    """PodiumManager with mocked container engine."""
    with (
        patch.object(ContainerEngine, "_request"),
        patch.object(ContainerEngine, "_run_subprocess"),
    ):
        mgr = PodiumManager(config_dir=tmp_config_dir)
    return mgr


@pytest.fixture
def mock_manager(manager):
    """PodiumManager with container engine mocked for successful operations."""
    engine = manager.engine
    engine.check_podman_available = MagicMock(return_value=True)
    engine.check_distrobox_available = MagicMock(return_value="1.7.2.1")
    engine.container_exists = MagicMock(return_value=False)
    engine.create_containers_from_config = MagicMock()
    engine.start_container = MagicMock()
    engine.stop_container = MagicMock()
    engine.export_application = MagicMock()
    engine.get_container_status = MagicMock(
        return_value=ContainerInfo(id="abc", name="test", status="stopped", image="ubuntu")
    )
    return manager


# --- Constructor ---


class TestConstructor:
    def test_creates_subsystems(self, manager):
        assert manager.scenes is not None
        assert manager.plays is not None
        assert manager.engine is not None


# --- Event bus ---


class TestEventBus:
    def test_subscribe_and_emit(self, manager):
        received = []
        manager.subscribe(EventType.PLAY_CREATED, lambda e, **kw: received.append(e))
        manager.emit(EventType.PLAY_CREATED)
        assert len(received) == 1
        assert received[0] == EventType.PLAY_CREATED

    def test_emit_with_kwargs(self, manager):
        received = []
        manager.subscribe(EventType.PLAY_CREATED, lambda e, **kw: received.append(kw))
        manager.emit(EventType.PLAY_CREATED, name="test")
        assert received[0]["name"] == "test"

    def test_multiple_subscribers(self, manager):
        results = []
        manager.subscribe(EventType.PLAY_CREATED, lambda e, **kw: results.append("a"))
        manager.subscribe(EventType.PLAY_CREATED, lambda e, **kw: results.append("b"))
        manager.emit(EventType.PLAY_CREATED)
        assert results == ["a", "b"]

    def test_unsubscribe(self, manager):
        received = []

        def cb(e, **kw):
            received.append(e)

        manager.subscribe(EventType.PLAY_CREATED, cb)
        manager.unsubscribe(EventType.PLAY_CREATED, cb)
        manager.emit(EventType.PLAY_CREATED)
        assert len(received) == 0

    def test_unsubscribe_nonexistent_noop(self, manager):
        def cb(e, **kw):
            return None

        manager.unsubscribe(EventType.PLAY_CREATED, cb)  # no error

    def test_error_in_handler_doesnt_crash(self, manager):
        def bad_handler(e, **kw):
            raise ValueError("handler exploded")

        received = []
        manager.subscribe(EventType.PLAY_CREATED, bad_handler)
        manager.subscribe(EventType.PLAY_CREATED, lambda e, **kw: received.append(e))
        manager.emit(EventType.PLAY_CREATED)
        # Second handler should still be called
        assert len(received) == 1

    def test_thread_safety_basic(self, manager):
        """Multiple threads subscribe and emit without crashing."""
        results = []
        manager.subscribe(EventType.PLAY_CREATED, lambda e, **kw: results.append(1))

        threads = []
        for _ in range(10):
            t = threading.Thread(target=lambda: manager.emit(EventType.PLAY_CREATED))
            threads.append(t)
            t.start()
        for t in threads:
            t.join(timeout=2)
        assert len(results) == 10


# --- Startup ---


class TestStartup:
    def test_successful_startup(self, mock_manager):
        mock_manager.startup()
        mock_manager.engine.check_podman_available.assert_called_once()
        mock_manager.engine.check_distrobox_available.assert_called_once()

    def test_podman_unavailable(self, mock_manager):
        mock_manager.engine.check_podman_available.return_value = False
        with pytest.raises(PodmanServiceUnavailable):
            mock_manager.startup()

    def test_distrobox_too_old(self, mock_manager):
        mock_manager.engine.check_distrobox_available.side_effect = IncompatibleDistroboxVersion(
            "too old"
        )
        with pytest.raises(IncompatibleDistroboxVersion):
            mock_manager.startup()

    def test_startup_emits_prereq_failed(self, mock_manager):
        events = []
        mock_manager.subscribe(
            EventType.PREREQUISITE_CHECK_FAILED, lambda e, **kw: events.append(kw)
        )
        mock_manager.engine.check_podman_available.return_value = False
        with pytest.raises(PodmanServiceUnavailable):
            mock_manager.startup()
        assert len(events) == 1

    def test_startup_emits_scenes_changed(self, mock_manager):
        events = []
        mock_manager.subscribe(EventType.SCENES_CHANGED, lambda e, **kw: events.append(e))
        mock_manager.startup()
        assert len(events) == 1


# --- Launch scene ---


class TestLaunchScene:
    def test_launch_success(self, mock_manager):
        mock_manager.startup()
        scene = mock_manager.create_scene("launch-test")
        mock_manager.launch_scene(scene.id)
        assert scene.state == SceneState.RUNNING

    def test_launch_creates_container_if_missing(self, mock_manager):
        mock_manager.startup()
        scene = mock_manager.create_scene("launch-create")
        mock_manager.engine.container_exists.return_value = False
        mock_manager.launch_scene(scene.id)
        mock_manager.engine.create_containers_from_config.assert_called()

    def test_launch_skips_create_if_exists(self, mock_manager):
        mock_manager.startup()
        scene = mock_manager.create_scene("launch-exists")
        mock_manager.engine.container_exists.return_value = True
        mock_manager.launch_scene(scene.id)
        mock_manager.engine.create_containers_from_config.assert_not_called()

    def test_launch_emits_state_changes(self, mock_manager):
        mock_manager.startup()
        scene = mock_manager.create_scene("launch-events")
        events = []
        mock_manager.subscribe(
            EventType.SCENE_STATE_CHANGED, lambda e, **kw: events.append(kw["scene"].state)
        )
        mock_manager.launch_scene(scene.id)
        assert SceneState.STARTING in events
        assert SceneState.RUNNING in events

    def test_launch_exports_autolaunch_apps(self, mock_manager):
        mock_manager.startup()
        scene = mock_manager.create_scene("launch-apps")
        mock_manager.scenes.add_application(scene.id, "vim", autolaunch=True)
        mock_manager.launch_scene(scene.id)
        mock_manager.engine.export_application.assert_called_with("launch-apps", "vim")

    def test_launch_error_transitions_to_error(self, mock_manager):
        mock_manager.startup()
        scene = mock_manager.create_scene("launch-fail")
        mock_manager.engine.start_container.side_effect = PodiumError("start failed")
        with pytest.raises(PodiumError):
            mock_manager.launch_scene(scene.id)
        assert scene.state == SceneState.ERROR

    def test_launch_error_emits_events(self, mock_manager):
        mock_manager.startup()
        scene = mock_manager.create_scene("launch-err-evt")
        mock_manager.engine.start_container.side_effect = PodiumError("nope")
        error_events = []
        mock_manager.subscribe(EventType.ERROR_OCCURRED, lambda e, **kw: error_events.append(kw))
        with pytest.raises(PodiumError):
            mock_manager.launch_scene(scene.id)
        assert len(error_events) == 1

    def test_launch_with_pending_changes_replaces_container(self, mock_manager):
        mock_manager.startup()
        scene = mock_manager.create_scene("launch-replace")
        mock_manager.scenes.add_application(scene.id, "vim")
        assert scene.has_pending_changes is True
        mock_manager.engine.container_exists.return_value = True
        mock_manager.engine.replace_containers_from_config = MagicMock()
        mock_manager.launch_scene(scene.id)
        mock_manager.engine.replace_containers_from_config.assert_called_once()
        assert scene.has_pending_changes is False

    def test_launch_without_pending_changes_no_replace(self, mock_manager):
        mock_manager.startup()
        scene = mock_manager.create_scene("launch-no-replace")
        assert scene.has_pending_changes is False
        mock_manager.engine.container_exists.return_value = True
        mock_manager.engine.replace_containers_from_config = MagicMock()
        mock_manager.launch_scene(scene.id)
        mock_manager.engine.replace_containers_from_config.assert_not_called()
        mock_manager.engine.create_containers_from_config.assert_not_called()


# --- Stop scene ---


class TestStopScene:
    def test_stop_success(self, mock_manager):
        mock_manager.startup()
        scene = mock_manager.create_scene("stop-test")
        mock_manager.launch_scene(scene.id)
        mock_manager.stop_scene(scene.id)
        assert scene.state == SceneState.STOPPED

    def test_stop_handles_already_stopped(self, mock_manager):
        mock_manager.startup()
        scene = mock_manager.create_scene("stop-already")
        mock_manager.launch_scene(scene.id)
        mock_manager.engine.stop_container.side_effect = ContainerAlreadyStopped("ok")
        mock_manager.stop_scene(scene.id)
        assert scene.state == SceneState.STOPPED

    def test_stop_error_transitions_to_error(self, mock_manager):
        mock_manager.startup()
        scene = mock_manager.create_scene("stop-fail")
        mock_manager.launch_scene(scene.id)
        mock_manager.engine.stop_container.side_effect = PodiumError("stop broke")
        with pytest.raises(PodiumError):
            mock_manager.stop_scene(scene.id)
        assert scene.state == SceneState.ERROR

    def test_stop_emits_state_changes(self, mock_manager):
        mock_manager.startup()
        scene = mock_manager.create_scene("stop-events")
        mock_manager.launch_scene(scene.id)
        events = []
        mock_manager.subscribe(
            EventType.SCENE_STATE_CHANGED, lambda e, **kw: events.append(kw["scene"].state)
        )
        mock_manager.stop_scene(scene.id)
        assert SceneState.STOPPING in events
        assert SceneState.STOPPED in events


# --- Restart scene ---


class TestRestartScene:
    def test_restart_stops_then_launches(self, mock_manager):
        mock_manager.startup()
        scene = mock_manager.create_scene("restart-test")
        mock_manager.launch_scene(scene.id)
        assert scene.state == SceneState.RUNNING
        mock_manager.restart_scene(scene.id)
        assert scene.state == SceneState.RUNNING
        # Stop and start both called
        mock_manager.engine.stop_container.assert_called()
        assert mock_manager.engine.start_container.call_count >= 2


# --- Dismiss error ---


class TestDismissError:
    def test_dismiss_error_resets_state(self, mock_manager):
        mock_manager.startup()
        scene = mock_manager.create_scene("error-test")
        mock_manager.engine.start_container.side_effect = PodiumError("fail")
        with pytest.raises(PodiumError):
            mock_manager.launch_scene(scene.id)
        assert scene.state == SceneState.ERROR

        mock_manager.engine.start_container.side_effect = None
        mock_manager.dismiss_error(scene.id)
        assert scene.state == SceneState.STOPPED

    def test_dismiss_error_emits_state_changed(self, mock_manager):
        mock_manager.startup()
        scene = mock_manager.create_scene("error-event")
        mock_manager.engine.start_container.side_effect = PodiumError("fail")
        with pytest.raises(PodiumError):
            mock_manager.launch_scene(scene.id)

        events = []
        mock_manager.subscribe(
            EventType.SCENE_STATE_CHANGED, lambda e, **kw: events.append(kw["scene"].state)
        )
        mock_manager.engine.start_container.side_effect = None
        mock_manager.dismiss_error(scene.id)
        assert SceneState.STOPPED in events


# --- Delete scene with container ---


class TestDeleteSceneWithContainer:
    def test_delete_with_container(self, mock_manager):
        mock_manager.startup()
        scene = mock_manager.create_scene("delete-container")
        mock_manager.engine.container_exists.return_value = True
        mock_manager.engine.delete_container = MagicMock()
        mock_manager.delete_scene(scene.id, delete_container=True)
        mock_manager.engine.delete_container.assert_called_once_with("delete-container", force=True)

    def test_delete_without_container(self, mock_manager):
        mock_manager.startup()
        scene = mock_manager.create_scene("delete-no-container")
        mock_manager.engine.delete_container = MagicMock()
        mock_manager.delete_scene(scene.id, delete_container=False)
        mock_manager.engine.delete_container.assert_not_called()

    def test_delete_container_not_exists(self, mock_manager):
        mock_manager.startup()
        scene = mock_manager.create_scene("delete-missing")
        mock_manager.engine.container_exists.return_value = False
        mock_manager.engine.delete_container = MagicMock()
        mock_manager.delete_scene(scene.id, delete_container=True)
        mock_manager.engine.delete_container.assert_not_called()


# --- Play convenience wrappers ---


class TestPlayWrappers:
    def test_create_play_emits_events(self, mock_manager):
        events = []
        mock_manager.subscribe(EventType.PLAY_CREATED, lambda e, **kw: events.append("created"))
        mock_manager.subscribe(EventType.PLAYS_CHANGED, lambda e, **kw: events.append("changed"))
        mock_manager.create_play("test")
        assert "created" in events
        assert "changed" in events

    def test_delete_play_emits_events(self, mock_manager):
        mock_manager.create_play("doomed")
        events = []
        mock_manager.subscribe(EventType.PLAY_DELETED, lambda e, **kw: events.append("deleted"))
        mock_manager.subscribe(EventType.PLAYS_CHANGED, lambda e, **kw: events.append("changed"))
        mock_manager.delete_play("doomed")
        assert "deleted" in events
        assert "changed" in events

    def test_rename_play_emits_events(self, mock_manager):
        mock_manager.create_play("old")
        events = []
        mock_manager.subscribe(EventType.PLAY_UPDATED, lambda e, **kw: events.append("updated"))
        mock_manager.subscribe(EventType.PLAYS_CHANGED, lambda e, **kw: events.append("changed"))
        mock_manager.rename_play("old", "new")
        assert "updated" in events
        assert "changed" in events


# --- Scene convenience wrappers ---


class TestSceneWrappers:
    def test_create_scene_emits_events(self, mock_manager):
        events = []
        mock_manager.subscribe(EventType.SCENE_CREATED, lambda e, **kw: events.append("created"))
        mock_manager.subscribe(EventType.SCENES_CHANGED, lambda e, **kw: events.append("changed"))
        mock_manager.create_scene("test")
        assert "created" in events
        assert "changed" in events

    def test_delete_scene_emits_events(self, mock_manager):
        mock_manager.startup()
        scene = mock_manager.create_scene("doomed")
        events = []
        mock_manager.subscribe(EventType.SCENE_DELETED, lambda e, **kw: events.append("deleted"))
        mock_manager.subscribe(EventType.SCENES_CHANGED, lambda e, **kw: events.append("changed"))
        mock_manager.delete_scene(scene.id)
        assert "deleted" in events
        assert "changed" in events

    def test_update_scene_emits_event(self, mock_manager):
        scene = mock_manager.create_scene("update")
        events = []
        mock_manager.subscribe(EventType.SCENE_UPDATED, lambda e, **kw: events.append("updated"))
        scene.icon = "new-icon"
        mock_manager.update_scene(scene)
        assert "updated" in events

    def test_clone_scene_emits_events(self, mock_manager):
        source = mock_manager.create_scene("original")
        events = []
        mock_manager.subscribe(EventType.SCENE_CREATED, lambda e, **kw: events.append("created"))
        mock_manager.subscribe(EventType.SCENES_CHANGED, lambda e, **kw: events.append("changed"))
        mock_manager.clone_scene(source.id, "clone")
        assert "created" in events
        assert "changed" in events


# --- Application convenience wrappers ---


class TestAppWrappers:
    def test_add_application_emits_event(self, mock_manager):
        scene = mock_manager.create_scene("app-wrapper-add")
        events = []
        mock_manager.subscribe(EventType.SCENE_UPDATED, lambda e, **kw: events.append("updated"))
        mock_manager.add_application(scene.id, "vim")
        assert "updated" in events
        assert len(scene.applications) == 1

    def test_remove_application_emits_event(self, mock_manager):
        scene = mock_manager.create_scene("app-wrapper-rm")
        mock_manager.add_application(scene.id, "vim")
        events = []
        mock_manager.subscribe(EventType.SCENE_UPDATED, lambda e, **kw: events.append("updated"))
        mock_manager.remove_application(scene.id, "vim")
        assert "updated" in events
        assert len(scene.applications) == 0


# --- Config watcher integration ---


# --- Reorder plays wrapper ---


class TestReorderPlaysWrapper:
    def test_reorder_emits_plays_changed(self, mock_manager):
        mock_manager.create_play("alpha")
        mock_manager.create_play("beta")
        events = []
        mock_manager.subscribe(EventType.PLAYS_CHANGED, lambda e, **kw: events.append("changed"))
        mock_manager.reorder_plays(["beta", "alpha"])
        assert "changed" in events


# --- Export/Import wrappers ---


class TestExportImportWrappers:
    def test_export_scene(self, mock_manager, tmp_path):
        mock_manager.startup()
        scene = mock_manager.create_scene("export-test")
        out_path = str(tmp_path / "export.yml")
        result = mock_manager.export_scene(scene.id, out_path)
        assert result == out_path

    def test_import_scene(self, mock_manager, tmp_path):
        import yaml

        mock_manager.startup()

        # Create a valid export file
        export_doc = {
            "podium_export_version": "1.0",
            "exported_by": "test",
            "scene_metadata": {
                "name": "imported",
                "icon": "application-x-executable",
                "applications": [],
                "environment_variables": {},
                "workspace": {"mode": "dynamic-new"},
            },
            "container_definition": {"image": "ubuntu:24.04"},
        }
        yml_path = tmp_path / "import.yml"
        yml_path.write_text(yaml.dump(export_doc))

        events = []
        mock_manager.subscribe(EventType.SCENE_CREATED, lambda e, **kw: events.append("created"))
        mock_manager.subscribe(EventType.SCENES_CHANGED, lambda e, **kw: events.append("changed"))
        scene = mock_manager.import_scene(str(yml_path))
        assert scene.name == "imported"
        assert "created" in events
        assert "changed" in events


# --- Async wrappers ---


class TestAsyncWrappers:
    def test_launch_scene_async(self, mock_manager):
        mock_manager.startup()
        scene = mock_manager.create_scene("async-launch")
        thread = mock_manager.launch_scene_async(scene.id)
        thread.join(timeout=5)
        assert scene.state == SceneState.RUNNING

    def test_stop_scene_async(self, mock_manager):
        mock_manager.startup()
        scene = mock_manager.create_scene("async-stop")
        mock_manager.launch_scene(scene.id)
        thread = mock_manager.stop_scene_async(scene.id)
        thread.join(timeout=5)
        assert scene.state == SceneState.STOPPED


# --- Config watcher with unknown scene ---


class TestConfigWatcherUnknownScene:
    def test_unknown_scene_reloads_all(self, mock_manager, tmp_config_dir):
        mock_manager.startup()
        events = []
        mock_manager.subscribe(EventType.SCENES_CHANGED, lambda e, **kw: events.append("changed"))

        # Trigger callback with a scene name that doesn't exist
        initial_count = len(events)
        mock_manager._on_config_file_changed("nonexistent-scene")
        assert len(events) > initial_count

    def test_running_scene_config_change_to_updating(self, mock_manager, tmp_config_dir):
        mock_manager.startup()
        scene = mock_manager.create_scene("update-test")
        mock_manager.launch_scene(scene.id)
        assert scene.state == SceneState.RUNNING

        events = []
        mock_manager.subscribe(
            EventType.SCENE_STATE_CHANGED, lambda e, **kw: events.append(kw["scene"].state)
        )

        # Manually edit the INI to add a NEW package (git) that is not in scene.applications
        # This makes reconcile_scene detect a change (ini has git, metadata doesn't)
        ini_path = os.path.join(tmp_config_dir, "scenes", "update-test.ini")
        with open(ini_path) as f:
            content = f.read()
        # Replace "additional_packages = " with "additional_packages = git"
        # ConfigParser may use "additional_packages =" or "additional_packages = "
        if "additional_packages = " in content:
            content = content.replace("additional_packages = ", "additional_packages = git")
        elif "additional_packages =" in content:
            content = content.replace("additional_packages =", "additional_packages = git")
        else:
            # Just append the package line in the right section
            content = content.rstrip() + "\nadditional_packages = git\n"
        with open(ini_path, "w") as f:
            f.write(content)

        mock_manager._on_config_file_changed("update-test")
        assert SceneState.UPDATING in events


# --- Launch scene export warning ---


class TestLaunchSceneExportWarning:
    def test_export_failure_logs_warning(self, mock_manager):
        mock_manager.startup()
        scene = mock_manager.create_scene("export-warn")
        mock_manager.scenes.add_application(scene.id, "vim", autolaunch=True)
        mock_manager.engine.export_application.side_effect = PodiumError("export failed")
        # Should not raise — warning is logged
        mock_manager.launch_scene(scene.id)
        assert scene.state == SceneState.RUNNING

    def test_launch_sleeps_between_apps(self, mock_manager):
        mock_manager.startup()
        scene = mock_manager.create_scene("sleep-test")
        mock_manager.scenes.add_application(scene.id, "vim", autolaunch=True)
        mock_manager.scenes.add_application(scene.id, "git", autolaunch=True)
        mock_manager.launch_scene(scene.id)
        assert mock_manager.engine.export_application.call_count == 2


class TestPrepareWorkspaceEvent:
    def test_launch_emits_prepare_workspace(self, mock_manager):
        mock_manager.startup()
        scene = mock_manager.create_scene("ws-test")
        events = []
        mock_manager.subscribe(
            EventType.PREPARE_WORKSPACE,
            lambda e, **kw: events.append(kw),
        )
        mock_manager.launch_scene(scene.id)
        assert len(events) == 1
        assert events[0]["scene"].name == "ws-test"
        assert events[0]["workspace_index"] == -1  # no pinned workspace

    def test_launch_emits_pinned_workspace_index(self, mock_manager):
        mock_manager.startup()
        scene = mock_manager.create_scene("ws-pinned")
        scene.workspace.pinned_workspace = 3
        mock_manager.update_scene(scene)
        events = []
        mock_manager.subscribe(
            EventType.PREPARE_WORKSPACE,
            lambda e, **kw: events.append(kw),
        )
        mock_manager.launch_scene(scene.id)
        assert events[0]["workspace_index"] == 3


class TestConfigWatcherIntegration:
    def test_startup_starts_watcher(self, mock_manager):
        mock_manager.startup()
        assert mock_manager.watcher.is_running is True
        mock_manager.shutdown()
        assert mock_manager.watcher.is_running is False

    def test_shutdown_stops_watcher(self, mock_manager):
        mock_manager.startup()
        mock_manager.shutdown()
        assert mock_manager.watcher.is_running is False

    def test_config_change_triggers_reconciliation(self, mock_manager, tmp_config_dir):
        mock_manager.startup()
        scene = mock_manager.create_scene("watcher-test")
        mock_manager.scenes.add_application(scene.id, "vim")

        # Reduce poll interval for testing
        mock_manager.watcher._poll_interval = 0.05
        mock_manager.watcher.stop()
        mock_manager.watcher.start()

        events = []
        mock_manager.subscribe(EventType.SCENE_UPDATED, lambda e, **kw: events.append("updated"))

        # Manually edit the INI file to add a package
        ini_path = os.path.join(tmp_config_dir, "scenes", "watcher-test.ini")
        time.sleep(0.15)
        with open(ini_path) as f:
            content = f.read()
        content = content.replace("additional_packages = vim", "additional_packages = vim git")
        with open(ini_path, "w") as f:
            f.write(content)

        # Wait for the watcher to detect and process
        time.sleep(0.3)
        mock_manager.shutdown()

        # The scene should have been reconciled
        assert len(events) > 0
