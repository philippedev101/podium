"""Tests for core.models — enums, dataclasses, serialization."""

import uuid

import pytest

from core.models import (
    AppSource,
    Application,
    ContainerInfo,
    ContainerStats,
    Play,
    Scene,
    SceneState,
    WorkspaceConfig,
    WorkspaceMode,
)


# --- Enum tests ---


class TestSceneState:
    def test_values(self):
        assert SceneState.STOPPED.value == "stopped"
        assert SceneState.STARTING.value == "starting"
        assert SceneState.RUNNING.value == "running"
        assert SceneState.STOPPING.value == "stopping"
        assert SceneState.UPDATING.value == "updating"
        assert SceneState.ERROR.value == "error"

    def test_member_count(self):
        assert len(SceneState) == 6


class TestAppSource:
    def test_values(self):
        assert AppSource.APT.value == "apt"
        assert AppSource.FLATPAK.value == "flatpak"
        assert AppSource.SNAP.value == "snap"
        assert AppSource.APPIMAGE.value == "appimage"

    def test_member_count(self):
        assert len(AppSource) == 4


class TestWorkspaceMode:
    def test_values(self):
        assert WorkspaceMode.STATIC.value == "static"
        assert WorkspaceMode.DYNAMIC_NEW.value == "dynamic-new"
        assert WorkspaceMode.DYNAMIC_REUSE.value == "dynamic-reuse"

    def test_member_count(self):
        assert len(WorkspaceMode) == 3


# --- Application ---


class TestApplication:
    def test_to_dict(self, sample_app):
        d = sample_app.to_dict()
        assert d == {"id": "vim", "source": "apt", "autolaunch": True}

    def test_from_dict_roundtrip(self, sample_app):
        d = sample_app.to_dict()
        restored = Application.from_dict(d)
        assert restored.id == sample_app.id
        assert restored.source == sample_app.source
        assert restored.autolaunch == sample_app.autolaunch

    def test_from_dict_defaults_source(self):
        app = Application.from_dict({"id": "curl"})
        assert app.source == AppSource.APT

    def test_from_dict_defaults_autolaunch(self):
        app = Application.from_dict({"id": "curl", "source": "flatpak"})
        assert app.autolaunch is True

    def test_from_dict_autolaunch_false(self):
        app = Application.from_dict({"id": "curl", "autolaunch": False})
        assert app.autolaunch is False

    def test_default_values(self):
        app = Application(id="test")
        assert app.source == AppSource.APT
        assert app.autolaunch is True


# --- WorkspaceConfig ---


class TestWorkspaceConfig:
    def test_to_dict_default(self):
        wc = WorkspaceConfig()
        d = wc.to_dict()
        assert d == {"mode": "dynamic-new"}
        assert "pinned_workspace" not in d
        assert "pinned_monitor" not in d

    def test_to_dict_with_pinned(self):
        wc = WorkspaceConfig(
            mode=WorkspaceMode.STATIC, pinned_workspace=2, pinned_monitor=1
        )
        d = wc.to_dict()
        assert d == {"mode": "static", "pinned_workspace": 2, "pinned_monitor": 1}

    def test_from_dict_roundtrip(self):
        wc = WorkspaceConfig(
            mode=WorkspaceMode.STATIC, pinned_workspace=3, pinned_monitor=0
        )
        d = wc.to_dict()
        restored = WorkspaceConfig.from_dict(d)
        assert restored.mode == wc.mode
        assert restored.pinned_workspace == wc.pinned_workspace
        assert restored.pinned_monitor == wc.pinned_monitor

    def test_from_dict_defaults(self):
        wc = WorkspaceConfig.from_dict({})
        assert wc.mode == WorkspaceMode.DYNAMIC_NEW
        assert wc.pinned_workspace is None
        assert wc.pinned_monitor is None


# --- Play ---


class TestPlay:
    def test_auto_generated_uuid(self):
        p = Play(name="test")
        uuid.UUID(p.id)  # validates format

    def test_to_dict(self, sample_play):
        d = sample_play.to_dict()
        assert d["name"] == "dev"
        assert d["order"] == 0
        assert "id" in d

    def test_from_dict_roundtrip(self, sample_play):
        d = sample_play.to_dict()
        restored = Play.from_dict(d)
        assert restored.id == sample_play.id
        assert restored.name == sample_play.name
        assert restored.order == sample_play.order

    def test_from_dict_default_order(self):
        p = Play.from_dict({"id": "abc", "name": "test"})
        assert p.order == 0


# --- Scene ---


class TestScene:
    def test_auto_generated_uuid(self):
        s = Scene(name="test")
        uuid.UUID(s.id)

    def test_to_metadata_dict(self, sample_scene):
        d = sample_scene.to_metadata_dict()
        assert d["name"] == "my-scene"
        assert d["format_version"] == "1.0"
        assert d["icon"] == "application-x-executable"
        assert len(d["applications"]) == 1
        assert d["applications"][0]["id"] == "vim"
        assert "workspace" in d
        # Runtime fields must NOT be in metadata
        assert "state" not in d
        assert "error_message" not in d
        assert "has_pending_changes" not in d
        # INI fields must NOT be in metadata
        assert "image" not in d
        assert "additional_packages" not in d
        assert "init_hooks" not in d
        assert "volumes" not in d

    def test_from_metadata_dict_roundtrip(self, sample_scene):
        d = sample_scene.to_metadata_dict()
        restored = Scene.from_metadata_dict(d)
        assert restored.id == sample_scene.id
        assert restored.name == sample_scene.name
        assert restored.play_id == sample_scene.play_id
        assert len(restored.applications) == 1
        assert restored.applications[0].id == "vim"

    def test_to_ini_dict_with_data(self):
        s = Scene(
            name="test",
            image="fedora:40",
            additional_packages=["vim", "git"],
            init_hooks=["echo hello", "echo world"],
            volumes=["/home:/home", "/tmp:/tmp"],
        )
        d = s.to_ini_dict()
        assert d["image"] == "fedora:40"
        assert d["additional_packages"] == "vim git"
        assert d["init_hooks"] == "echo hello\necho world"
        assert d["volumes"] == "/home:/home\n/tmp:/tmp"

    def test_to_ini_dict_empty_lists(self):
        s = Scene(name="test", image="ubuntu:24.04")
        d = s.to_ini_dict()
        assert d == {"image": "ubuntu:24.04"}
        assert "additional_packages" not in d
        assert "init_hooks" not in d
        assert "volumes" not in d

    def test_runtime_fields_defaults(self):
        s = Scene(name="test")
        assert s.state == SceneState.STOPPED
        assert s.error_message is None
        assert s.has_pending_changes is False

    def test_from_metadata_dict_defaults(self):
        d = {"id": "abc", "name": "test"}
        s = Scene.from_metadata_dict(d)
        assert s.format_version == "1.0"
        assert s.play_id == ""
        assert s.icon == "application-x-executable"
        assert s.applications == []
        assert s.environment_variables == {}


# --- ContainerInfo / ContainerStats ---


class TestContainerInfo:
    def test_instantiation(self):
        ci = ContainerInfo(id="abc", name="test", status="running", image="ubuntu:24.04")
        assert ci.id == "abc"
        assert ci.name == "test"
        assert ci.status == "running"
        assert ci.image == "ubuntu:24.04"


class TestContainerStats:
    def test_instantiation(self):
        cs = ContainerStats(
            cpu_percent=12.5,
            mem_usage_bytes=1024,
            mem_limit_bytes=4096,
        )
        assert cs.cpu_percent == 12.5
        assert cs.mem_usage_bytes == 1024
        assert cs.mem_limit_bytes == 4096
        assert cs.net_input_bytes == 0
        assert cs.net_output_bytes == 0

    def test_with_network(self):
        cs = ContainerStats(
            cpu_percent=0.0,
            mem_usage_bytes=0,
            mem_limit_bytes=0,
            net_input_bytes=100,
            net_output_bytes=200,
        )
        assert cs.net_input_bytes == 100
        assert cs.net_output_bytes == 200
