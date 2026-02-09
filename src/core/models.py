"""Data classes and enums for the Podium core library."""

import uuid
from dataclasses import dataclass, field
from enum import Enum


class SceneState(Enum):
    """Lifecycle state of a Scene's container."""

    STOPPED = "stopped"
    STARTING = "starting"
    RUNNING = "running"
    STOPPING = "stopping"
    UPDATING = "updating"
    ERROR = "error"


class AppSource(Enum):
    """Installation source for an application."""

    APT = "apt"
    FLATPAK = "flatpak"
    SNAP = "snap"
    APPIMAGE = "appimage"


class WorkspaceMode(Enum):
    """GNOME workspace behavior for a Scene."""

    STATIC = "static"
    DYNAMIC_NEW = "dynamic-new"
    DYNAMIC_REUSE = "dynamic-reuse"


@dataclass
class Application:
    """An application managed within a Scene."""

    id: str
    source: AppSource = AppSource.APT
    autolaunch: bool = True

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "source": self.source.value,
            "autolaunch": self.autolaunch,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "Application":
        return cls(
            id=data["id"],
            source=AppSource(data.get("source", "apt")),
            autolaunch=data.get("autolaunch", True),
        )


@dataclass
class WorkspaceConfig:
    """GNOME workspace integration settings for a Scene."""

    mode: WorkspaceMode = WorkspaceMode.DYNAMIC_NEW
    pinned_workspace: int | None = None
    pinned_monitor: int | None = None

    def to_dict(self) -> dict[str, str | int]:
        d: dict[str, str | int] = {"mode": self.mode.value}
        if self.pinned_workspace is not None:
            d["pinned_workspace"] = self.pinned_workspace
        if self.pinned_monitor is not None:
            d["pinned_monitor"] = self.pinned_monitor
        return d

    @classmethod
    def from_dict(cls, data: dict) -> "WorkspaceConfig":
        return cls(
            mode=WorkspaceMode(data.get("mode", "dynamic-new")),
            pinned_workspace=data.get("pinned_workspace"),
            pinned_monitor=data.get("pinned_monitor"),
        )


@dataclass
class Play:
    """A top-level organizational unit containing Scenes."""

    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    name: str = ""
    order: int = 0

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "order": self.order,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "Play":
        return cls(
            id=data["id"],
            name=data["name"],
            order=data.get("order", 0),
        )


@dataclass
class Scene:
    """A launchable container environment with applications and metadata."""

    format_version: str = "1.0"
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    name: str = ""
    play_id: str = ""
    icon: str = "application-x-executable"
    applications: list[Application] = field(default_factory=list)
    environment_variables: dict[str, str] = field(default_factory=dict)
    workspace: WorkspaceConfig = field(default_factory=WorkspaceConfig)

    # Runtime-only fields (not persisted to metadata)
    state: SceneState = field(default=SceneState.STOPPED, repr=False)
    error_message: str | None = field(default=None, repr=False)
    has_pending_changes: bool = field(default=False, repr=False)

    # INI-sourced fields (container definition)
    image: str = "ubuntu:24.04"
    additional_packages: list[str] = field(default_factory=list)
    init_hooks: list[str] = field(default_factory=list)
    volumes: list[str] = field(default_factory=list)

    def to_metadata_dict(self) -> dict:
        """Serialize to metadata.json format (Podium-specific data)."""
        return {
            "format_version": self.format_version,
            "id": self.id,
            "name": self.name,
            "play_id": self.play_id,
            "icon": self.icon,
            "applications": [app.to_dict() for app in self.applications],
            "environment_variables": dict(self.environment_variables),
            "workspace": self.workspace.to_dict(),
        }

    def to_ini_dict(self) -> dict:
        """Serialize to distrobox.ini key-value pairs."""
        d = {"image": self.image}
        if self.additional_packages:
            d["additional_packages"] = " ".join(self.additional_packages)
        if self.init_hooks:
            d["init_hooks"] = "\n".join(self.init_hooks)
        if self.volumes:
            d["volumes"] = "\n".join(self.volumes)
        return d

    @classmethod
    def from_metadata_dict(cls, data: dict) -> "Scene":
        """Create a Scene from metadata.json content."""
        return cls(
            format_version=data.get("format_version", "1.0"),
            id=data["id"],
            name=data["name"],
            play_id=data.get("play_id", ""),
            icon=data.get("icon", "application-x-executable"),
            applications=[Application.from_dict(a) for a in data.get("applications", [])],
            environment_variables=dict(data.get("environment_variables", {})),
            workspace=WorkspaceConfig.from_dict(data.get("workspace", {})),
        )


@dataclass
class ContainerInfo:
    """Summary information about a Podman container."""

    id: str
    name: str
    status: str
    image: str


@dataclass
class ContainerStats:
    """Resource usage statistics for a running container."""

    cpu_percent: float
    mem_usage_bytes: int
    mem_limit_bytes: int
    net_input_bytes: int = 0
    net_output_bytes: int = 0
