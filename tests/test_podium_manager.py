"""Tests for core.podium_manager — event bus, launch/stop, startup."""

import threading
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
