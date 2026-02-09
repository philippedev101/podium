"""Tests for core.dbus_service — method dispatch, signals, properties."""

import sys
from unittest.mock import MagicMock, patch

import pytest

# Mock GI modules before importing dbus_service
gi_mock = MagicMock()
gio_mock = MagicMock()
glib_mock = MagicMock()


# GLib.Variant should pass through for assertions
class FakeVariant:
    def __init__(self, type_str, value):
        self.type_str = type_str
        self.value = value

    def __repr__(self):
        return f"Variant({self.type_str!r}, {self.value!r})"


glib_mock.Variant = FakeVariant
glib_mock.SOURCE_REMOVE = False
glib_mock.idle_add = MagicMock(side_effect=lambda fn: fn())  # execute immediately

gio_mock.DBusNodeInfo.new_for_xml.return_value = MagicMock()

# Patch gi.repository before importing
sys.modules.setdefault("gi", gi_mock)
sys.modules.setdefault("gi.repository", MagicMock(Gio=gio_mock, GLib=glib_mock))

from core.models import Play, Scene, SceneState  # noqa: E402
from core.podium_manager import EventType  # noqa: E402


@pytest.fixture
def mock_manager():
    mgr = MagicMock()
    mgr.plays.list_plays.return_value = [
        Play(id="p1", name="dev", order=0),
    ]
    mgr.scenes.list_scenes.return_value = [
        Scene(id="s1", name="my-scene", play_id="p1", state=SceneState.STOPPED),
    ]
    mgr.scenes.get_scene.return_value = Scene(
        id="s1", name="my-scene", play_id="p1", state=SceneState.STOPPED
    )
    return mgr


@pytest.fixture
def service(mock_manager):
    with patch.dict(
        sys.modules,
        {
            "gi": gi_mock,
            "gi.repository": MagicMock(Gio=gio_mock, GLib=glib_mock),
        },
    ):
        # Re-import to get fresh module with mocked gi
        import importlib

        import core.dbus_service as dbus_mod

        importlib.reload(dbus_mod)

        svc = dbus_mod.DbusService(mock_manager, version="0.1.0")
        # Register with mock connection
        mock_conn = MagicMock()
        svc.register(mock_conn)
        return svc


@pytest.fixture
def invocation():
    inv = MagicMock()
    return inv


@pytest.fixture
def parameters():
    params = MagicMock()
    return params


# --- Method dispatch ---


class TestMethodDispatch:
    def test_get_plays(self, service, invocation, parameters):
        service._on_method_call(None, None, None, None, "GetPlays", parameters, invocation)
        invocation.return_value.assert_called_once()
        result = invocation.return_value.call_args[0][0]
        assert result.type_str == "(aa{sv})"

    def test_get_scenes_for_play(self, service, invocation, parameters):
        parameters.unpack.return_value = ("p1",)
        service._on_method_call(None, None, None, None, "GetScenesForPlay", parameters, invocation)
        invocation.return_value.assert_called_once()
        result = invocation.return_value.call_args[0][0]
        assert result.type_str == "(aa{sv})"

    def test_get_active_scene(self, service, invocation, parameters):
        service._on_method_call(None, None, None, None, "GetActiveScene", parameters, invocation)
        invocation.return_value.assert_called_once()
        result = invocation.return_value.call_args[0][0]
        assert result.type_str == "((ss))"

    def test_get_scene_status(self, service, invocation, parameters):
        parameters.unpack.return_value = ("s1",)
        service._on_method_call(None, None, None, None, "GetSceneStatus", parameters, invocation)
        invocation.return_value.assert_called_once()
        result = invocation.return_value.call_args[0][0]
        assert result.type_str == "(a{sv})"

    def test_unknown_method(self, service, invocation, parameters):
        service._on_method_call(None, None, None, None, "FakeMethod", parameters, invocation)
        invocation.return_dbus_error.assert_called_once()
        error_name = invocation.return_dbus_error.call_args[0][0]
        assert "UnknownMethod" in error_name

    def test_exception_returns_dbus_error(self, service, invocation, parameters):
        service._manager.plays.list_plays.side_effect = RuntimeError("db crash")
        service._on_method_call(None, None, None, None, "GetPlays", parameters, invocation)
        invocation.return_dbus_error.assert_called_once()


# --- Launch / Stop ---


class TestLaunchStopMethods:
    def test_launch_scene_stopped(self, service, invocation, parameters):
        parameters.unpack.return_value = ("s1",)
        service._on_method_call(None, None, None, None, "LaunchScene", parameters, invocation)
        invocation.return_value.assert_called_once()
        result = invocation.return_value.call_args[0][0]
        assert result.type_str == "(b)"
        assert result.value == (True,)

    def test_launch_scene_already_running(self, service, invocation, parameters, mock_manager):
        running_scene = Scene(id="s1", name="my-scene", state=SceneState.RUNNING)
        mock_manager.scenes.get_scene.return_value = running_scene
        parameters.unpack.return_value = ("s1",)
        service._on_method_call(None, None, None, None, "LaunchScene", parameters, invocation)
        result = invocation.return_value.call_args[0][0]
        assert result.value == (False,)

    def test_stop_scene_running(self, service, invocation, parameters, mock_manager):
        running_scene = Scene(id="s1", name="my-scene", state=SceneState.RUNNING)
        mock_manager.scenes.get_scene.return_value = running_scene
        parameters.unpack.return_value = ("s1",)
        service._on_method_call(None, None, None, None, "StopScene", parameters, invocation)
        result = invocation.return_value.call_args[0][0]
        assert result.value == (True,)

    def test_stop_scene_not_running(self, service, invocation, parameters):
        parameters.unpack.return_value = ("s1",)
        service._on_method_call(None, None, None, None, "StopScene", parameters, invocation)
        result = invocation.return_value.call_args[0][0]
        assert result.value == (False,)


# --- SwitchToScene ---


class TestSwitchToScene:
    def test_running_scene(self, service, invocation, parameters, mock_manager):
        running = Scene(id="s1", name="scene", state=SceneState.RUNNING)
        mock_manager.scenes.get_scene.return_value = running
        parameters.unpack.return_value = ("s1",)
        service._on_method_call(None, None, None, None, "SwitchToScene", parameters, invocation)
        result = invocation.return_value.call_args[0][0]
        assert result.value == (True,)

    def test_stopped_scene(self, service, invocation, parameters):
        parameters.unpack.return_value = ("s1",)
        service._on_method_call(None, None, None, None, "SwitchToScene", parameters, invocation)
        result = invocation.return_value.call_args[0][0]
        assert result.value == (False,)


# --- Properties ---


class TestProperties:
    def test_active_scene_id(self, service):
        result = service._on_get_property(None, None, None, None, "ActiveSceneID")
        assert result.type_str == "s"
        assert result.value == ""

    def test_version(self, service):
        result = service._on_get_property(None, None, None, None, "Version")
        assert result.type_str == "s"
        assert result.value == "0.1.0"

    def test_unknown_property(self, service):
        result = service._on_get_property(None, None, None, None, "Unknown")
        assert result is None


# --- Signal emission / active scene tracking ---


class TestSignalEmission:
    def test_scene_running_sets_active(self, service):
        scene = Scene(id="s1", name="my-scene", state=SceneState.RUNNING)
        service._on_scene_state_changed(EventType.SCENE_STATE_CHANGED, scene=scene)
        assert service._active_scene_id == "s1"
        assert service._active_scene_name == "my-scene"

    def test_scene_stopped_clears_active(self, service):
        # First set active
        scene = Scene(id="s1", name="my-scene", state=SceneState.RUNNING)
        service._on_scene_state_changed(EventType.SCENE_STATE_CHANGED, scene=scene)
        # Then stop
        scene.state = SceneState.STOPPED
        service._on_scene_state_changed(EventType.SCENE_STATE_CHANGED, scene=scene)
        assert service._active_scene_id == ""
        assert service._active_scene_name == ""

    def test_other_scene_stop_doesnt_clear_active(self, service):
        # Set active scene
        scene1 = Scene(id="s1", name="scene-1", state=SceneState.RUNNING)
        service._on_scene_state_changed(EventType.SCENE_STATE_CHANGED, scene=scene1)
        # Stop a different scene
        scene2 = Scene(id="s2", name="scene-2", state=SceneState.STOPPED)
        service._on_scene_state_changed(EventType.SCENE_STATE_CHANGED, scene=scene2)
        assert service._active_scene_id == "s1"

    def test_scene_error_clears_active(self, service):
        scene = Scene(id="s1", name="my-scene", state=SceneState.RUNNING)
        service._on_scene_state_changed(EventType.SCENE_STATE_CHANGED, scene=scene)
        scene.state = SceneState.ERROR
        scene.error_message = "boom"
        service._on_scene_state_changed(EventType.SCENE_STATE_CHANGED, scene=scene)
        assert service._active_scene_id == ""

    def test_no_scene_kwarg_noop(self, service):
        service._on_scene_state_changed(EventType.SCENE_STATE_CHANGED)  # no crash

    def test_plays_changed_emits_signal(self, service):
        conn = service._connection
        service._on_plays_changed(EventType.PLAYS_CHANGED)
        conn.emit_signal.assert_called()

    def test_scenes_changed_emits_signal(self, service):
        conn = service._connection
        scene = Scene(id="s1", name="test", play_id="p1")
        service._on_scenes_changed(EventType.SCENES_CHANGED, scene=scene)
        conn.emit_signal.assert_called()


# --- Event subscriptions wired ---


class TestUnregister:
    def test_unregister_with_connection(self, service):
        conn = service._connection
        service.unregister()
        conn.unregister_object.assert_called_once()
        assert service._registration_id == 0

    def test_unregister_without_connection(self, mock_manager):
        with patch.dict(
            sys.modules,
            {
                "gi": gi_mock,
                "gi.repository": MagicMock(Gio=gio_mock, GLib=glib_mock),
            },
        ):
            import importlib

            import core.dbus_service as dbus_mod

            importlib.reload(dbus_mod)
            svc = dbus_mod.DbusService(mock_manager, version="0.1.0")
            # Don't register — _connection is None
            svc.unregister()  # should not crash


class TestLaunchStopExceptions:
    def test_launch_exception_returns_false(self, service, invocation, parameters, mock_manager):
        mock_manager.scenes.get_scene.side_effect = RuntimeError("boom")
        parameters.unpack.return_value = ("s1",)
        service._on_method_call(None, None, None, None, "LaunchScene", parameters, invocation)
        result = invocation.return_value.call_args[0][0]
        assert result.value == (False,)

    def test_stop_exception_returns_false(self, service, invocation, parameters, mock_manager):
        mock_manager.scenes.get_scene.side_effect = RuntimeError("boom")
        parameters.unpack.return_value = ("s1",)
        service._on_method_call(None, None, None, None, "StopScene", parameters, invocation)
        result = invocation.return_value.call_args[0][0]
        assert result.value == (False,)

    def test_switch_exception_returns_false(self, service, invocation, parameters, mock_manager):
        mock_manager.scenes.get_scene.side_effect = RuntimeError("boom")
        parameters.unpack.return_value = ("s1",)
        service._on_method_call(None, None, None, None, "SwitchToScene", parameters, invocation)
        result = invocation.return_value.call_args[0][0]
        assert result.value == (False,)


class TestSceneToVariantErrorMessage:
    def test_error_message_included(self, service):
        scene = Scene(
            id="s1",
            name="err",
            play_id="p1",
            state=SceneState.ERROR,
            error_message="container died",
        )
        variant = service._scene_to_variant(scene)
        assert "error_message" in variant

    def test_no_error_message_omitted(self, service):
        scene = Scene(id="s1", name="ok", play_id="p1", state=SceneState.STOPPED)
        variant = service._scene_to_variant(scene)
        assert "error_message" not in variant


class TestEmitSignalEdgeCases:
    def test_no_connection_noop(self, service):
        service._connection = None
        # Should not crash
        service._emit_signal("PlaysChanged", None)

    def test_emit_signal_exception_suppressed(self, service):
        service._connection.emit_signal.side_effect = RuntimeError("bus error")
        # Should not crash — error is logged and suppressed
        service._emit_signal("PlaysChanged", None)


class TestSetMonitorLayout:
    def test_set_monitor_layout(self, service, invocation, parameters):
        monitors = [{"index": 0, "name": "HDMI-1", "width": 1920, "height": 1080}]
        parameters.unpack.return_value = (monitors,)
        service._on_method_call(None, None, None, None, "SetMonitorLayout", parameters, invocation)
        invocation.return_value.assert_called_once()
        result = invocation.return_value.call_args[0][0]
        assert result.type_str == "(b)"
        assert result.value == (True,)
        assert len(service._monitor_layout) == 1

    def test_get_monitor_layout_empty(self, service, invocation, parameters):
        service._on_method_call(None, None, None, None, "GetMonitorLayout", parameters, invocation)
        invocation.return_value.assert_called_once()
        result = invocation.return_value.call_args[0][0]
        assert result.type_str == "(aa{sv})"

    def test_get_monitor_layout_after_set(self, service, invocation, parameters):
        # Set some monitors with raw values (as they'd come unpacked from D-Bus)
        service._monitor_layout = [{"index": 0, "name": "DP-1", "width": 2560, "height": 1440}]
        service._on_method_call(None, None, None, None, "GetMonitorLayout", parameters, invocation)
        result = invocation.return_value.call_args[0][0]
        assert result.type_str == "(aa{sv})"
        # The result contains FakeVariant-wrapped monitor data
        monitors = result.value[0]
        assert len(monitors) == 1


class TestPrepareWorkspace:
    def test_emit_prepare_workspace(self, service):
        conn = service._connection
        service.emit_prepare_workspace("s1", "my-scene", 2)
        # Signal should be emitted via idle_add (which we mock to run immediately)
        conn.emit_signal.assert_called()

    def test_on_prepare_workspace_event(self, service):
        scene = Scene(id="s1", name="my-scene", state=SceneState.STARTING)
        conn = service._connection
        conn.emit_signal.reset_mock()
        service._on_prepare_workspace(EventType.PREPARE_WORKSPACE, scene=scene, workspace_index=3)
        conn.emit_signal.assert_called()

    def test_on_prepare_workspace_no_scene(self, service):
        conn = service._connection
        conn.emit_signal.reset_mock()
        service._on_prepare_workspace(EventType.PREPARE_WORKSPACE)
        conn.emit_signal.assert_not_called()


class TestEventSubscriptions:
    def test_subscribes_to_events(self, mock_manager, service):
        subscribe_calls = [c[0][0] for c in mock_manager.subscribe.call_args_list]
        assert EventType.PLAYS_CHANGED in subscribe_calls
        assert EventType.SCENES_CHANGED in subscribe_calls
        assert EventType.SCENE_STATE_CHANGED in subscribe_calls
        assert EventType.PLAY_CREATED in subscribe_calls
        assert EventType.PLAY_DELETED in subscribe_calls
        assert EventType.SCENE_CREATED in subscribe_calls
        assert EventType.SCENE_DELETED in subscribe_calls
        assert EventType.PREPARE_WORKSPACE in subscribe_calls
