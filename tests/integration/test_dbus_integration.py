"""D-Bus integration tests — requires gi and session bus, auto-skips in CI."""

from __future__ import annotations

import os
from unittest.mock import MagicMock

import pytest

gi = pytest.importorskip("gi")
gi.require_version("Gio", "2.0")
gi.require_version("GLib", "2.0")
from gi.repository import GLib  # noqa: E402

requires_dbus = pytest.mark.skipif(
    not os.environ.get("DBUS_SESSION_BUS_ADDRESS"),
    reason="DBUS_SESSION_BUS_ADDRESS not set",
)

pytestmark = [pytest.mark.integration, requires_dbus]


@pytest.fixture
def mock_manager():
    """A mock PodiumManager with minimal play/scene data."""
    from core.models import Play, Scene, SceneState

    mgr = MagicMock()
    mgr.plays.list_plays.return_value = [
        Play(id="p1", name="dev", order=0),
    ]
    mgr.scenes.list_scenes.return_value = [
        Scene(id="s1", name="test-scene", play_id="p1", state=SceneState.STOPPED),
    ]
    mgr.scenes.get_scene.return_value = Scene(
        id="s1", name="test-scene", play_id="p1", state=SceneState.STOPPED
    )
    return mgr


@pytest.fixture
def dbus_service(mock_manager):
    """Create a DbusService instance (not registered on real bus)."""
    from core.dbus_service import DbusService

    return DbusService(mock_manager, version="0.1.0")


class TestDbusServiceCreation:
    def test_service_creates_successfully(self, dbus_service):
        assert dbus_service is not None

    def test_node_info_parsed(self, dbus_service):
        assert dbus_service._node_info is not None
        assert len(dbus_service._node_info.interfaces) > 0

    def test_interface_name_correct(self, dbus_service):
        iface = dbus_service._node_info.interfaces[0]
        assert iface.name == "io.github.philippedev101.Podium"


class TestDbusMethodHandlers:
    def test_get_plays_returns_variant(self, dbus_service):
        result = dbus_service._handle_get_plays()
        assert isinstance(result, GLib.Variant)
        assert result.get_type_string() == "(aa{sv})"

    def test_get_scenes_for_play_returns_variant(self, dbus_service):
        result = dbus_service._handle_get_scenes_for_play("p1")
        assert isinstance(result, GLib.Variant)
        assert result.get_type_string() == "(aa{sv})"

    def test_get_active_scene_returns_variant(self, dbus_service):
        result = dbus_service._handle_get_active_scene()
        assert isinstance(result, GLib.Variant)
        assert result.get_type_string() == "((ss))"

    def test_get_scene_status_returns_variant(self, dbus_service):
        result = dbus_service._handle_get_scene_status("s1")
        assert isinstance(result, GLib.Variant)
        assert result.get_type_string() == "(a{sv})"


class TestDbusProperties:
    def test_version_property(self, dbus_service):
        result = dbus_service._on_get_property(None, None, None, None, "Version")
        assert result is not None
        assert result.get_string() == "0.1.0"

    def test_active_scene_id_property(self, dbus_service):
        result = dbus_service._on_get_property(None, None, None, None, "ActiveSceneID")
        assert result is not None
        assert result.get_string() == ""

    def test_unknown_property_returns_none(self, dbus_service):
        result = dbus_service._on_get_property(None, None, None, None, "NonExistent")
        assert result is None
