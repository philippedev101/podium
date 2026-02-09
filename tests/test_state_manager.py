"""Tests for core.state_manager — file I/O, atomic writes, INI/JSON, reconciliation."""

import json
import os

import pytest

from core.exceptions import ConfigurationFileError, PlayNotFound, SceneNotFound
from core.models import AppSource, Application, Play, Scene, WorkspaceConfig
from core.state_manager import StateManager, _safe_filename


# --- _safe_filename ---


class TestSafeFilename:
    def test_basic(self):
        assert _safe_filename("hello") == "hello"

    def test_strips_special_chars(self):
        assert _safe_filename("my@scene!") == "myscene"

    def test_replaces_spaces(self):
        assert _safe_filename("my scene") == "my_scene"

    def test_empty_string(self):
        assert _safe_filename("") == "unnamed"

    def test_only_special_chars(self):
        assert _safe_filename("@#$") == "unnamed"

    def test_preserves_hyphens_and_underscores(self):
        assert _safe_filename("my-scene_v2") == "my-scene_v2"


# --- StateManager constructor ---


class TestStateManagerInit:
    def test_creates_subdirectories(self, tmp_path):
        config_dir = str(tmp_path / "config")
        sm = StateManager(config_dir=config_dir)
        assert os.path.isdir(os.path.join(config_dir, "scenes"))
        assert os.path.isdir(os.path.join(config_dir, "metadata"))
        assert os.path.isdir(os.path.join(config_dir, "plays"))


# --- Play I/O ---


class TestPlayIO:
    def test_write_and_read_roundtrip(self, state_manager):
        play = Play(name="dev", order=0)
        state_manager.write_play(play)
        loaded = state_manager.read_play("dev")
        assert loaded.id == play.id
        assert loaded.name == "dev"
        assert loaded.order == 0

    def test_list_plays_sorted_by_order(self, state_manager):
        state_manager.write_play(Play(name="z-last", order=2))
        state_manager.write_play(Play(name="a-first", order=0))
        state_manager.write_play(Play(name="m-middle", order=1))
        plays = state_manager.list_plays()
        assert [p.name for p in plays] == ["a-first", "m-middle", "z-last"]

    def test_list_plays_empty(self, state_manager):
        assert state_manager.list_plays() == []

    def test_delete_play(self, state_manager):
        state_manager.write_play(Play(name="temp", order=0))
        state_manager.delete_play("temp")
        with pytest.raises(PlayNotFound):
            state_manager.read_play("temp")

    def test_read_play_not_found(self, state_manager):
        with pytest.raises(PlayNotFound, match="not found"):
            state_manager.read_play("nonexistent")

    def test_delete_play_not_found(self, state_manager):
        with pytest.raises(PlayNotFound, match="not found"):
            state_manager.delete_play("nonexistent")


# --- Scene I/O ---


class TestSceneIO:
    def test_write_creates_both_files(self, state_manager, sample_scene):
        state_manager.write_scene(sample_scene)
        ini_path = state_manager._scene_ini_path(sample_scene.name)
        meta_path = state_manager._scene_metadata_path(sample_scene.name)
        assert os.path.exists(ini_path)
        assert os.path.exists(meta_path)

    def test_write_and_read_roundtrip(self, state_manager, sample_scene):
        state_manager.write_scene(sample_scene)
        loaded = state_manager.read_scene("my-scene")
        assert loaded.id == sample_scene.id
        assert loaded.name == "my-scene"
        assert loaded.image == "ubuntu:24.04"
        assert len(loaded.applications) == 1
        assert loaded.applications[0].id == "vim"

    def test_discover_scenes(self, state_manager, sample_scene):
        state_manager.write_scene(sample_scene)
        names = state_manager.discover_scenes()
        assert "my-scene" in names

    def test_discover_scenes_empty(self, state_manager):
        assert state_manager.discover_scenes() == []

    def test_delete_scene(self, state_manager, sample_scene):
        state_manager.write_scene(sample_scene)
        state_manager.delete_scene("my-scene")
        with pytest.raises(SceneNotFound):
            state_manager.read_scene("my-scene")

    def test_delete_scene_not_found(self, state_manager):
        with pytest.raises(SceneNotFound, match="not found"):
            state_manager.delete_scene("nonexistent")

    def test_read_scene_missing_metadata(self, state_manager):
        with pytest.raises(SceneNotFound, match="metadata not found"):
            state_manager.read_scene("nonexistent")

    def test_read_scene_missing_ini(self, state_manager, sample_scene):
        """Scene loads even without INI file (just a warning)."""
        state_manager.write_scene(sample_scene)
        # Remove the INI file
        ini_path = state_manager._scene_ini_path(sample_scene.name)
        os.remove(ini_path)
        loaded = state_manager.read_scene("my-scene")
        assert loaded.name == "my-scene"
        # INI fields will have defaults since INI was missing
        assert loaded.image == "ubuntu:24.04"  # default from Scene class

    def test_malformed_json_raises(self, state_manager):
        meta_path = state_manager._scene_metadata_path("bad")
        with open(meta_path, "w") as f:
            f.write("{invalid json")
        with pytest.raises(ConfigurationFileError):
            state_manager.read_scene("bad")


# --- INI parsing ---


class TestINIParsing:
    def test_additional_packages_split(self, state_manager):
        scene = Scene(
            name="pkg-test",
            additional_packages=["vim", "git", "curl"],
        )
        state_manager.write_scene(scene)
        loaded = state_manager.read_scene("pkg-test")
        assert set(loaded.additional_packages) == {"vim", "git", "curl"}

    def test_init_hooks_split(self, state_manager):
        scene = Scene(
            name="hook-test",
            init_hooks=["echo hello", "echo world"],
        )
        state_manager.write_scene(scene)
        loaded = state_manager.read_scene("hook-test")
        assert "echo hello" in loaded.init_hooks
        assert "echo world" in loaded.init_hooks

    def test_volumes_split(self, state_manager):
        scene = Scene(
            name="vol-test",
            volumes=["/home:/home", "/tmp:/tmp"],
        )
        state_manager.write_scene(scene)
        loaded = state_manager.read_scene("vol-test")
        assert "/home:/home" in loaded.volumes
        assert "/tmp:/tmp" in loaded.volumes

    def test_section_name_fallback(self, state_manager, tmp_config_dir):
        """INI with wrong section name still loads via fallback."""
        scene = Scene(name="fallback-test")
        state_manager.write_scene(scene)
        # Rewrite INI with different section name
        ini_path = state_manager._scene_ini_path("fallback-test")
        with open(ini_path, "w") as f:
            f.write("[other-section]\nimage = fedora:40\n")
        loaded = state_manager.read_scene("fallback-test")
        assert loaded.image == "fedora:40"


# --- Reconciliation ---


class TestReconciliation:
    def test_app_in_ini_not_in_metadata(self, state_manager):
        scene = Scene(
            name="recon1",
            applications=[],
            additional_packages=["vim", "git"],
        )
        changed = state_manager.reconcile_scene(scene)
        assert changed is True
        app_ids = {a.id for a in scene.applications}
        assert "vim" in app_ids
        assert "git" in app_ids

    def test_app_in_metadata_not_in_ini(self, state_manager):
        scene = Scene(
            name="recon2",
            applications=[Application(id="vim", source=AppSource.APT)],
            additional_packages=[],
        )
        changed = state_manager.reconcile_scene(scene)
        assert changed is True
        assert len(scene.applications) == 0

    def test_already_in_sync(self, state_manager):
        scene = Scene(
            name="recon3",
            applications=[Application(id="vim", source=AppSource.APT)],
            additional_packages=["vim"],
        )
        changed = state_manager.reconcile_scene(scene)
        assert changed is False

    def test_non_apt_apps_preserved(self, state_manager):
        flatpak_app = Application(id="firefox", source=AppSource.FLATPAK)
        scene = Scene(
            name="recon4",
            applications=[flatpak_app],
            additional_packages=["vim"],
        )
        changed = state_manager.reconcile_scene(scene)
        assert changed is True
        app_ids = {a.id for a in scene.applications}
        assert "firefox" in app_ids  # flatpak preserved
        assert "vim" in app_ids  # added from INI

    def test_mixed_reconciliation(self, state_manager):
        """App removed from INI + app added to INI simultaneously."""
        scene = Scene(
            name="recon5",
            applications=[
                Application(id="vim", source=AppSource.APT),
                Application(id="removed", source=AppSource.APT),
            ],
            additional_packages=["vim", "added"],
        )
        changed = state_manager.reconcile_scene(scene)
        assert changed is True
        app_ids = {a.id for a in scene.applications}
        assert "vim" in app_ids
        assert "added" in app_ids
        assert "removed" not in app_ids


# --- Atomic write ---


class TestAtomicWrite:
    def test_atomic_write_creates_file(self, state_manager, tmp_config_dir):
        path = os.path.join(tmp_config_dir, "test.txt")
        state_manager._atomic_write(path, "hello world")
        with open(path) as f:
            assert f.read() == "hello world"

    def test_atomic_write_overwrites(self, state_manager, tmp_config_dir):
        path = os.path.join(tmp_config_dir, "test.txt")
        state_manager._atomic_write(path, "first")
        state_manager._atomic_write(path, "second")
        with open(path) as f:
            assert f.read() == "second"
