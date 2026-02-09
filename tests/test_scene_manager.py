"""Tests for core.scene_manager — CRUD, state machine, app management."""

import pytest

from core.exceptions import DuplicateName, InvalidStateTransition, SceneNotFound
from core.models import AppSource, Application, ContainerInfo, Scene, SceneState
from core.state_manager import StateManager


# --- Load / sync ---


class TestLoadAllScenes:
    def test_discovers_and_caches(self, scene_manager, state_manager, mock_engine):
        # Write a scene to disk first
        scene = Scene(name="test-scene", image="ubuntu:24.04")
        state_manager.write_scene(scene)

        scene_manager.load_all_scenes()
        loaded = scene_manager.list_scenes()
        assert len(loaded) == 1
        assert loaded[0].name == "test-scene"

    def test_empty_when_no_scenes(self, scene_manager):
        scene_manager.load_all_scenes()
        assert scene_manager.list_scenes() == []


class TestSyncRuntimeState:
    def test_running_container(self, scene_manager, mock_engine):
        mock_engine.container_exists.return_value = True
        mock_engine.get_container_status.return_value = ContainerInfo(
            id="abc", name="test", status="running", image="ubuntu"
        )
        scene = scene_manager.create_scene("test")
        scene_manager._sync_runtime_state(scene)
        assert scene.state == SceneState.RUNNING

    def test_stopped_container(self, scene_manager, mock_engine):
        mock_engine.container_exists.return_value = True
        mock_engine.get_container_status.return_value = ContainerInfo(
            id="abc", name="test", status="exited", image="ubuntu"
        )
        scene = scene_manager.create_scene("test")
        scene_manager._sync_runtime_state(scene)
        assert scene.state == SceneState.STOPPED

    def test_no_container(self, scene_manager, mock_engine):
        mock_engine.container_exists.return_value = False
        scene = scene_manager.create_scene("test")
        scene_manager._sync_runtime_state(scene)
        assert scene.state == SceneState.STOPPED

    def test_error_defaults_to_stopped(self, scene_manager, mock_engine):
        mock_engine.container_exists.side_effect = Exception("network error")
        scene = scene_manager.create_scene("test")
        scene_manager._sync_runtime_state(scene)
        assert scene.state == SceneState.STOPPED


# --- CRUD ---


class TestSceneCRUD:
    def test_create_scene(self, scene_manager):
        scene = scene_manager.create_scene("new-scene", play_id="pid", image="fedora:40")
        assert scene.name == "new-scene"
        assert scene.play_id == "pid"
        assert scene.image == "fedora:40"

    def test_create_duplicate_raises(self, scene_manager):
        scene_manager.create_scene("dup")
        with pytest.raises(DuplicateName):
            scene_manager.create_scene("dup")

    def test_get_scene_by_id(self, scene_manager):
        scene = scene_manager.create_scene("by-id")
        fetched = scene_manager.get_scene(scene.id)
        assert fetched.name == "by-id"

    def test_get_scene_not_found(self, scene_manager):
        with pytest.raises(SceneNotFound):
            scene_manager.get_scene("nonexistent-id")

    def test_get_scene_by_name(self, scene_manager):
        scene_manager.create_scene("by-name")
        fetched = scene_manager.get_scene_by_name("by-name")
        assert fetched.name == "by-name"

    def test_get_scene_by_name_not_found(self, scene_manager):
        with pytest.raises(SceneNotFound):
            scene_manager.get_scene_by_name("missing")

    def test_list_scenes_all(self, scene_manager):
        scene_manager.create_scene("a")
        scene_manager.create_scene("b")
        assert len(scene_manager.list_scenes()) == 2

    def test_list_scenes_by_play(self, scene_manager):
        s1 = scene_manager.create_scene("s1", play_id="p1")
        s2 = scene_manager.create_scene("s2", play_id="p2")
        result = scene_manager.list_scenes(play_id="p1")
        assert len(result) == 1
        assert result[0].name == "s1"

    def test_update_scene(self, scene_manager):
        scene = scene_manager.create_scene("update-me")
        scene.icon = "custom-icon"
        scene_manager.update_scene(scene)
        fetched = scene_manager.get_scene(scene.id)
        assert fetched.icon == "custom-icon"

    def test_delete_scene(self, scene_manager):
        scene = scene_manager.create_scene("delete-me")
        name = scene_manager.delete_scene(scene.id)
        assert name == "delete-me"
        with pytest.raises(SceneNotFound):
            scene_manager.get_scene(scene.id)

    def test_delete_scene_not_found(self, scene_manager):
        with pytest.raises(SceneNotFound):
            scene_manager.delete_scene("bad-id")


# --- Clone ---


class TestCloneScene:
    def test_clone_basic(self, scene_manager):
        source = scene_manager.create_scene("original", image="fedora:40")
        clone = scene_manager.clone_scene(source.id, "clone-1")
        assert clone.name == "clone-1"
        assert clone.id != source.id
        assert clone.image == "fedora:40"
        assert clone.play_id == source.play_id

    def test_clone_deep_copies_apps(self, scene_manager):
        source = scene_manager.create_scene("src")
        scene_manager.add_application(source.id, "vim")
        clone = scene_manager.clone_scene(source.id, "dst")
        # Modify clone apps to ensure they're independent
        assert len(clone.applications) == 1
        clone.applications[0].autolaunch = False
        assert source.applications[0].autolaunch is True

    def test_clone_duplicate_name_raises(self, scene_manager):
        source = scene_manager.create_scene("src2")
        scene_manager.create_scene("taken")
        with pytest.raises(DuplicateName):
            scene_manager.clone_scene(source.id, "taken")


# --- State machine ---


class TestStateMachine:
    @pytest.mark.parametrize(
        "from_state,to_state",
        [
            (SceneState.STOPPED, SceneState.STARTING),
            (SceneState.STOPPED, SceneState.UPDATING),
            (SceneState.STOPPED, SceneState.ERROR),
            (SceneState.STARTING, SceneState.RUNNING),
            (SceneState.STARTING, SceneState.ERROR),
            (SceneState.RUNNING, SceneState.STOPPING),
            (SceneState.RUNNING, SceneState.UPDATING),
            (SceneState.RUNNING, SceneState.ERROR),
            (SceneState.STOPPING, SceneState.STOPPED),
            (SceneState.STOPPING, SceneState.ERROR),
            (SceneState.UPDATING, SceneState.STOPPED),
            (SceneState.UPDATING, SceneState.STARTING),
            (SceneState.UPDATING, SceneState.ERROR),
            (SceneState.ERROR, SceneState.STOPPED),
            (SceneState.ERROR, SceneState.STARTING),
        ],
    )
    def test_valid_transition(self, scene_manager, from_state, to_state):
        scene = scene_manager.create_scene(f"trans-{from_state.value}-{to_state.value}")
        scene.state = from_state  # force state for testing
        scene_manager.transition_state(scene.id, to_state)
        assert scene.state == to_state

    @pytest.mark.parametrize(
        "from_state,to_state",
        [
            (SceneState.STOPPED, SceneState.RUNNING),
            (SceneState.STOPPED, SceneState.STOPPING),
            (SceneState.STARTING, SceneState.STOPPED),
            (SceneState.STARTING, SceneState.STOPPING),
            (SceneState.RUNNING, SceneState.STARTING),
            (SceneState.RUNNING, SceneState.STOPPED),
            (SceneState.STOPPING, SceneState.RUNNING),
            (SceneState.STOPPING, SceneState.STARTING),
            (SceneState.ERROR, SceneState.RUNNING),
            (SceneState.ERROR, SceneState.STOPPING),
        ],
    )
    def test_invalid_transition(self, scene_manager, from_state, to_state):
        scene = scene_manager.create_scene(f"bad-{from_state.value}-{to_state.value}")
        scene.state = from_state
        with pytest.raises(InvalidStateTransition):
            scene_manager.transition_state(scene.id, to_state)

    def test_error_sets_message(self, scene_manager):
        scene = scene_manager.create_scene("err-msg")
        scene_manager.transition_state(scene.id, SceneState.ERROR, error_message="boom")
        assert scene.error_message == "boom"

    def test_transition_out_of_error_clears_message(self, scene_manager):
        scene = scene_manager.create_scene("err-clear")
        scene_manager.transition_state(scene.id, SceneState.ERROR, error_message="boom")
        scene_manager.transition_state(scene.id, SceneState.STOPPED)
        assert scene.error_message is None

    def test_dismiss_error(self, scene_manager):
        scene = scene_manager.create_scene("dismiss")
        scene_manager.transition_state(scene.id, SceneState.ERROR, error_message="oops")
        scene_manager.dismiss_error(scene.id)
        assert scene.state == SceneState.STOPPED
        assert scene.error_message is None

    def test_dismiss_error_noop_if_not_error(self, scene_manager):
        scene = scene_manager.create_scene("no-dismiss")
        scene_manager.dismiss_error(scene.id)
        assert scene.state == SceneState.STOPPED


# --- App management ---


class TestAppManagement:
    def test_add_application(self, scene_manager):
        scene = scene_manager.create_scene("app-add")
        scene_manager.add_application(scene.id, "vim")
        assert len(scene.applications) == 1
        assert scene.applications[0].id == "vim"

    def test_add_application_idempotent(self, scene_manager):
        scene = scene_manager.create_scene("app-dup")
        scene_manager.add_application(scene.id, "vim")
        scene_manager.add_application(scene.id, "vim")  # should be no-op
        assert len(scene.applications) == 1

    def test_add_apt_app_updates_packages(self, scene_manager):
        scene = scene_manager.create_scene("app-pkg")
        scene_manager.add_application(scene.id, "git", source=AppSource.APT)
        assert "git" in scene.additional_packages

    def test_add_non_apt_app_no_packages(self, scene_manager):
        scene = scene_manager.create_scene("app-flat")
        scene_manager.add_application(scene.id, "firefox", source=AppSource.FLATPAK)
        assert "firefox" not in scene.additional_packages

    def test_remove_application(self, scene_manager):
        scene = scene_manager.create_scene("app-rm")
        scene_manager.add_application(scene.id, "vim")
        scene_manager.remove_application(scene.id, "vim")
        assert len(scene.applications) == 0

    def test_remove_syncs_packages(self, scene_manager):
        scene = scene_manager.create_scene("app-rm-pkg")
        scene_manager.add_application(scene.id, "vim", source=AppSource.APT)
        scene_manager.remove_application(scene.id, "vim")
        assert "vim" not in scene.additional_packages

    def test_remove_nonexistent_noop(self, scene_manager):
        scene = scene_manager.create_scene("app-rm-none")
        scene_manager.remove_application(scene.id, "nonexistent")  # no error

    def test_toggle_autolaunch(self, scene_manager):
        scene = scene_manager.create_scene("app-toggle")
        scene_manager.add_application(scene.id, "vim")
        result = scene_manager.toggle_autolaunch(scene.id, "vim")
        assert result is False
        result = scene_manager.toggle_autolaunch(scene.id, "vim")
        assert result is True

    def test_toggle_autolaunch_missing_app(self, scene_manager):
        scene = scene_manager.create_scene("app-toggle-bad")
        with pytest.raises(SceneNotFound):
            scene_manager.toggle_autolaunch(scene.id, "missing")

    def test_get_autolaunch_apps(self, scene_manager):
        scene = scene_manager.create_scene("app-auto")
        scene_manager.add_application(scene.id, "vim", autolaunch=True)
        scene_manager.add_application(scene.id, "git", autolaunch=False)
        auto = scene_manager.get_autolaunch_apps(scene.id)
        assert len(auto) == 1
        assert auto[0].id == "vim"

    def test_has_pending_changes(self, scene_manager):
        scene = scene_manager.create_scene("app-pending")
        assert scene.has_pending_changes is False
        scene_manager.add_application(scene.id, "vim")
        assert scene.has_pending_changes is True
