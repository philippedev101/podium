"""Podium Core Library — public API."""

from core.container_engine import ContainerEngine
from core.exceptions import (
    ApplicationLaunchFailed,
    ConfigurationFileError,
    ContainerAlreadyRunning,
    ContainerAlreadyStopped,
    ContainerCreationFailed,
    ContainerImageNotFound,
    ContainerNotFound,
    DistroboxNotFound,
    DuplicateName,
    IncompatibleDistroboxVersion,
    InvalidStateTransition,
    PackageInstallationFailed,
    PlayNotFound,
    PodiumError,
    PodmanServiceUnavailable,
    SceneNotFound,
)
from core.log_config import get_logger, setup_logging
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
from core.play_manager import PlayManager
from core.podium_manager import EventType, PodiumManager
from core.scene_manager import SceneManager
from core.state_manager import StateManager

__all__ = [
    # Orchestrator
    "PodiumManager",
    "EventType",
    # Managers
    "PlayManager",
    "SceneManager",
    "StateManager",
    "ContainerEngine",
    # Models
    "Scene",
    "SceneState",
    "Play",
    "Application",
    "AppSource",
    "WorkspaceConfig",
    "WorkspaceMode",
    "ContainerInfo",
    "ContainerStats",
    # Exceptions
    "PodiumError",
    "PodmanServiceUnavailable",
    "DistroboxNotFound",
    "IncompatibleDistroboxVersion",
    "ContainerNotFound",
    "ContainerAlreadyRunning",
    "ContainerAlreadyStopped",
    "ContainerCreationFailed",
    "ConfigurationFileError",
    "SceneNotFound",
    "PlayNotFound",
    "DuplicateName",
    "ContainerImageNotFound",
    "PackageInstallationFailed",
    "ApplicationLaunchFailed",
    "InvalidStateTransition",
    # Logging
    "setup_logging",
    "get_logger",
]
