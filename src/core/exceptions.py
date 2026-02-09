"""Custom exception hierarchy for the Podium core library."""


class PodiumError(Exception):
    """Base exception for all Podium errors."""


# --- Prerequisite errors ---


class PodmanServiceUnavailable(PodiumError):
    """The Podman socket is not reachable."""


class DistroboxNotFound(PodiumError):
    """The distrobox command is not installed."""


class IncompatibleDistroboxVersion(PodiumError):
    """The installed distrobox version is too old."""


# --- Container errors ---


class ContainerNotFound(PodiumError):
    """The requested container does not exist."""


class ContainerAlreadyRunning(PodiumError):
    """The container is already running."""


class ContainerAlreadyStopped(PodiumError):
    """The container is already stopped."""


class ContainerCreationFailed(PodiumError):
    """Container creation via distrobox-assemble failed."""


# --- Configuration errors ---


class ConfigurationFileError(PodiumError):
    """A configuration file could not be read or parsed."""


class SceneNotFound(PodiumError):
    """The requested Scene does not exist."""


class PlayNotFound(PodiumError):
    """The requested Play does not exist."""


class DuplicateName(PodiumError):
    """A Play or Scene with this name already exists."""


# --- Workflow errors ---


class ContainerImageNotFound(PodiumError):
    """The specified container image could not be pulled."""


class PackageInstallationFailed(PodiumError):
    """Package installation inside the container failed."""


class ApplicationLaunchFailed(PodiumError):
    """An application failed to launch inside the container."""


# --- State errors ---


class InvalidStateTransition(PodiumError):
    """The requested state transition is not valid."""
