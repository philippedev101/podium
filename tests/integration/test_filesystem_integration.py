"""Filesystem integration tests — always run, no external dependencies."""

import os
import threading

import pytest

from core.models import AppSource, WorkspaceConfig, WorkspaceMode
from core.play_manager import PlayManager
from core.scene_manager import SceneManager
from core.state_manager import StateManager

pytestmark = pytest.mark.integration


@pytest.fixture
def config_dir(tmp_path):
    """Temporary config directory for integration tests."""
    return str(tmp_path / "podium-config")


@pytest.fixture
def state_manager(config_dir):
    return StateManager(config_dir=config_dir)


@pytest.fixture
def mock_engine():
    from unittest.mock import MagicMock

    from core.container_engine import ContainerEngine

    engine = MagicMock(spec=ContainerEngine)
    engine.container_exists.return_value = False
    return engine


@pytest.fixture
def scene_manager(state_manager, mock_engine):
    return SceneManager(state_manager, mock_engine)


@pytest.fixture
def play_manager(state_manager):
    return PlayManager(state_manager)


class TestFullLifecycle:
    """End-to-end lifecycle: create, read, update, delete multiple scenes and plays."""

    def test_create_plays_and_scenes(self, state_manager, scene_manager, play_manager, config_dir):
        # Create plays
        p1 = play_manager.create_play("Development")
        p2 = play_manager.create_play("Staging")

        # Create scenes in plays
        scene_manager.create_scene("web-dev", play_id=p1.id, image="node:20")
        s2 = scene_manager.create_scene("api-dev", play_id=p1.id, image="python:3.12")
        scene_manager.create_scene("staging-env", play_id=p2.id, image="ubuntu:24.04")

        # Verify directory structure
        scenes_dir = os.path.join(config_dir, "scenes")
        metadata_dir = os.path.join(config_dir, "metadata")
        plays_dir = os.path.join(config_dir, "plays")

        assert os.path.isdir(scenes_dir)
        assert os.path.isdir(metadata_dir)
        assert os.path.isdir(plays_dir)

        # Verify files exist
        assert os.path.exists(os.path.join(metadata_dir, "web-dev.json"))
        assert os.path.exists(os.path.join(scenes_dir, "web-dev.ini"))
        assert os.path.exists(os.path.join(metadata_dir, "api-dev.json"))
        assert os.path.exists(os.path.join(metadata_dir, "staging-env.json"))

        # List scenes
        all_scenes = scene_manager.list_scenes()
        assert len(all_scenes) == 3

        dev_scenes = scene_manager.list_scenes(play_id=p1.id)
        assert len(dev_scenes) == 2

        # Read back and verify
        loaded = state_manager.read_scene("web-dev")
        assert loaded.name == "web-dev"
        assert loaded.image == "node:20"
        assert loaded.play_id == p1.id

        # Delete one scene
        scene_manager.delete_scene(s2.id)
        assert len(scene_manager.list_scenes()) == 2
        assert not os.path.exists(os.path.join(metadata_dir, "api-dev.json"))
        assert not os.path.exists(os.path.join(scenes_dir, "api-dev.ini"))

        # Delete play
        play_manager.delete_play("Development")
        assert len(play_manager.list_plays()) == 1

    def test_update_scene_persists(self, scene_manager, state_manager):
        scene = scene_manager.create_scene("updatable", image="alpine:3.19")
        scene.icon = "custom-icon"
        scene.environment_variables = {"FOO": "bar", "BAZ": "qux"}
        scene_manager.update_scene(scene)

        loaded = state_manager.read_scene("updatable")
        assert loaded.icon == "custom-icon"
        assert loaded.environment_variables == {"FOO": "bar", "BAZ": "qux"}

    def test_clone_scene(self, scene_manager, state_manager):
        original = scene_manager.create_scene("original", image="fedora:40")
        scene_manager.add_application(original.id, "vim")
        scene_manager.add_application(original.id, "git")

        clone = scene_manager.clone_scene(original.id, "clone-of-original")
        assert clone.name == "clone-of-original"
        assert clone.image == "fedora:40"
        assert len(clone.applications) == 2

        # Verify independence — changing clone doesn't affect original
        clone.icon = "different-icon"
        scene_manager.update_scene(clone)

        reloaded_original = state_manager.read_scene("original")
        assert reloaded_original.icon == "application-x-executable"


class TestConcurrentWriteSafety:
    """Verify atomic writes don't corrupt data under concurrent access."""

    def test_concurrent_scene_creation(self, scene_manager):
        errors = []
        scenes_created = []

        def create_scene(name):
            try:
                s = scene_manager.create_scene(name, image="ubuntu:24.04")
                scenes_created.append(s)
            except Exception as e:
                errors.append(e)

        threads = [threading.Thread(target=create_scene, args=(f"scene-{i}",)) for i in range(10)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        assert len(errors) == 0, f"Errors during concurrent creation: {errors}"
        assert len(scenes_created) == 10
        all_scenes = scene_manager.list_scenes()
        assert len(all_scenes) == 10


class TestReconciliationRoundtrip:
    """Test reconciliation when INI is manually edited."""

    def test_manual_ini_edit_reconciles(self, scene_manager, state_manager, config_dir):
        scene = scene_manager.create_scene("reconcile-me", image="ubuntu:24.04")
        scene_manager.add_application(scene.id, "vim")

        # Manually edit the INI to add a package
        ini_path = os.path.join(config_dir, "scenes", "reconcile-me.ini")
        with open(ini_path) as f:
            content = f.read()
        content = content.replace("additional_packages = vim", "additional_packages = vim git curl")
        with open(ini_path, "w") as f:
            f.write(content)

        # Reload and reconcile
        loaded = state_manager.read_scene("reconcile-me")
        changed = state_manager.reconcile_scene(loaded)
        assert changed is True

        apt_apps = {a.id for a in loaded.applications if a.source == AppSource.APT}
        assert "git" in apt_apps
        assert "curl" in apt_apps
        assert "vim" in apt_apps


class TestLargeData:
    """Verify no truncation with large datasets."""

    def test_many_applications(self, scene_manager, state_manager):
        scene = scene_manager.create_scene("big-scene", image="ubuntu:24.04")
        for i in range(50):
            scene_manager.add_application(scene.id, f"app-{i:03d}")

        loaded = state_manager.read_scene("big-scene")
        assert len(loaded.applications) == 50

    def test_many_volumes(self, scene_manager, state_manager):
        scene = scene_manager.create_scene("volume-scene", image="ubuntu:24.04")
        scene.volumes = [f"/host/path-{i}:/container/path-{i}" for i in range(30)]
        scene_manager.update_scene(scene)

        loaded = state_manager.read_scene("volume-scene")
        assert len(loaded.volumes) == 30

    def test_long_init_hooks(self, scene_manager, state_manager):
        scene = scene_manager.create_scene("hooks-scene", image="ubuntu:24.04")
        scene.init_hooks = [
            f"apt-get install -y package-{i} && echo 'Installed package-{i}'" for i in range(20)
        ]
        scene_manager.update_scene(scene)

        loaded = state_manager.read_scene("hooks-scene")
        assert len(loaded.init_hooks) == 20
        assert "package-19" in loaded.init_hooks[-1]


class TestEdgeCases:
    """Edge cases: unicode names, special characters."""

    def test_unicode_scene_name(self, scene_manager, state_manager):
        scene_manager.create_scene("développement-café", image="ubuntu:24.04")
        loaded = state_manager.read_scene("développement-café")
        assert loaded.name == "développement-café"

    def test_scene_with_empty_collections(self, scene_manager, state_manager):
        scene_manager.create_scene("minimal", image="alpine:3.19")
        loaded = state_manager.read_scene("minimal")
        assert loaded.applications == []
        assert loaded.environment_variables == {}
        assert loaded.volumes == []
        assert loaded.init_hooks == []

    def test_workspace_config_roundtrip(self, scene_manager, state_manager):
        scene = scene_manager.create_scene("workspace-test", image="ubuntu:24.04")
        scene.workspace = WorkspaceConfig(
            mode=WorkspaceMode.STATIC,
            pinned_workspace=3,
            pinned_monitor=1,
        )
        scene_manager.update_scene(scene)

        loaded = state_manager.read_scene("workspace-test")
        assert loaded.workspace.mode == WorkspaceMode.STATIC
        assert loaded.workspace.pinned_workspace == 3
        assert loaded.workspace.pinned_monitor == 1
