"""Shared fixtures for Podium test suite."""

import os
import tempfile

import pytest

from core.models import AppSource, Application, Play, Scene, WorkspaceConfig


@pytest.fixture
def tmp_config_dir(tmp_path):
    """Temporary config directory with scenes/, metadata/, plays/ subdirs."""
    for subdir in ("scenes", "metadata", "plays"):
        (tmp_path / subdir).mkdir()
    return str(tmp_path)


@pytest.fixture
def sample_app():
    return Application(id="vim", source=AppSource.APT, autolaunch=True)


@pytest.fixture
def sample_play():
    return Play(name="dev", order=0)


@pytest.fixture
def sample_scene(sample_play, sample_app):
    return Scene(
        name="my-scene",
        play_id=sample_play.id,
        image="ubuntu:24.04",
        applications=[sample_app],
        additional_packages=["vim"],
    )


@pytest.fixture
def state_manager(tmp_config_dir):
    from core.state_manager import StateManager

    return StateManager(config_dir=tmp_config_dir)


@pytest.fixture
def mock_engine():
    from unittest.mock import MagicMock

    from core.container_engine import ContainerEngine
    from core.models import ContainerInfo

    engine = MagicMock(spec=ContainerEngine)
    engine.check_podman_available.return_value = True
    engine.check_distrobox_available.return_value = "1.7.2.1"
    engine.container_exists.return_value = False
    engine.get_container_status.return_value = ContainerInfo(
        id="abc123", name="test", status="stopped", image="ubuntu:24.04"
    )
    return engine


@pytest.fixture
def scene_manager(state_manager, mock_engine):
    from core.scene_manager import SceneManager

    return SceneManager(state_manager, mock_engine)


@pytest.fixture
def play_manager(state_manager):
    from core.play_manager import PlayManager

    return PlayManager(state_manager)
