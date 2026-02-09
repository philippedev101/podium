"""Tests for core.exceptions — hierarchy, instantiation, messages."""

import pytest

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

ALL_EXCEPTIONS = [
    PodmanServiceUnavailable,
    DistroboxNotFound,
    IncompatibleDistroboxVersion,
    ContainerNotFound,
    ContainerAlreadyRunning,
    ContainerAlreadyStopped,
    ContainerCreationFailed,
    ConfigurationFileError,
    SceneNotFound,
    PlayNotFound,
    DuplicateName,
    ContainerImageNotFound,
    PackageInstallationFailed,
    ApplicationLaunchFailed,
    InvalidStateTransition,
]


class TestPodiumErrorBase:
    def test_is_exception(self):
        assert issubclass(PodiumError, Exception)

    def test_instantiation(self):
        e = PodiumError("something broke")
        assert str(e) == "something broke"

    def test_can_raise_and_catch(self):
        with pytest.raises(PodiumError):
            raise PodiumError("test")


class TestAllSubclasses:
    @pytest.mark.parametrize("exc_cls", ALL_EXCEPTIONS)
    def test_is_subclass_of_podium_error(self, exc_cls):
        assert issubclass(exc_cls, PodiumError)

    @pytest.mark.parametrize("exc_cls", ALL_EXCEPTIONS)
    def test_instantiation_with_message(self, exc_cls):
        e = exc_cls("test message")
        assert str(e) == "test message"

    @pytest.mark.parametrize("exc_cls", ALL_EXCEPTIONS)
    def test_catchable_as_podium_error(self, exc_cls):
        with pytest.raises(PodiumError):
            raise exc_cls("test")


class TestPrerequisiteErrors:
    @pytest.mark.parametrize(
        "exc_cls",
        [PodmanServiceUnavailable, DistroboxNotFound, IncompatibleDistroboxVersion],
    )
    def test_group(self, exc_cls):
        assert issubclass(exc_cls, PodiumError)


class TestContainerErrors:
    @pytest.mark.parametrize(
        "exc_cls",
        [
            ContainerNotFound,
            ContainerAlreadyRunning,
            ContainerAlreadyStopped,
            ContainerCreationFailed,
        ],
    )
    def test_group(self, exc_cls):
        assert issubclass(exc_cls, PodiumError)


class TestConfigErrors:
    @pytest.mark.parametrize(
        "exc_cls",
        [ConfigurationFileError, SceneNotFound, PlayNotFound, DuplicateName],
    )
    def test_group(self, exc_cls):
        assert issubclass(exc_cls, PodiumError)


class TestWorkflowErrors:
    @pytest.mark.parametrize(
        "exc_cls",
        [ContainerImageNotFound, PackageInstallationFailed, ApplicationLaunchFailed],
    )
    def test_group(self, exc_cls):
        assert issubclass(exc_cls, PodiumError)


class TestStateErrors:
    def test_invalid_state_transition(self):
        assert issubclass(InvalidStateTransition, PodiumError)
