"""D-Bus service exposing Podium operations to the GNOME Shell extension."""

from gi.repository import Gio, GLib

from core.log_config import get_logger
from core.models import Play, Scene, SceneState

log = get_logger("dbus_service")

INTERFACE_NAME = "io.github.philippedev101.Podium"
OBJECT_PATH = "/io/github/philippedev101/Podium"

INTROSPECTION_XML = """
<node>
  <interface name="io.github.philippedev101.Podium">

    <!-- Methods -->
    <method name="GetPlays">
      <arg direction="out" type="aa{sv}" name="plays"/>
    </method>
    <method name="GetScenesForPlay">
      <arg direction="in" type="s" name="play_id"/>
      <arg direction="out" type="aa{sv}" name="scenes"/>
    </method>
    <method name="GetActiveScene">
      <arg direction="out" type="(ss)" name="active_scene"/>
    </method>
    <method name="GetSceneStatus">
      <arg direction="in" type="s" name="scene_id"/>
      <arg direction="out" type="a{sv}" name="status"/>
    </method>
    <method name="LaunchScene">
      <arg direction="in" type="s" name="scene_id"/>
      <arg direction="out" type="b" name="success"/>
    </method>
    <method name="StopScene">
      <arg direction="in" type="s" name="scene_id"/>
      <arg direction="out" type="b" name="success"/>
    </method>
    <method name="SwitchToScene">
      <arg direction="in" type="s" name="scene_id"/>
      <arg direction="out" type="b" name="success"/>
    </method>
    <method name="SetMonitorLayout">
      <arg direction="in" type="aa{sv}" name="monitors"/>
      <arg direction="out" type="b" name="success"/>
    </method>
    <method name="GetMonitorLayout">
      <arg direction="out" type="aa{sv}" name="monitors"/>
    </method>

    <!-- Signals -->
    <signal name="PlaysChanged"/>
    <signal name="PrepareWorkspace">
      <arg type="s" name="scene_id"/>
      <arg type="s" name="scene_name"/>
      <arg type="i" name="workspace_index"/>
    </signal>
    <signal name="ScenesChanged">
      <arg type="s" name="play_id"/>
    </signal>
    <signal name="SceneStatusChanged">
      <arg type="s" name="scene_id"/>
      <arg type="s" name="new_status"/>
      <arg type="s" name="status_message"/>
    </signal>
    <signal name="ActiveSceneChanged">
      <arg type="s" name="scene_id"/>
      <arg type="s" name="scene_name"/>
    </signal>

    <!-- Properties -->
    <property name="ActiveSceneID" type="s" access="read"/>
    <property name="Version" type="s" access="read"/>

  </interface>
</node>
"""


class DbusService:
    """Exposes PodiumManager over D-Bus for the GNOME Shell extension."""

    def __init__(self, manager, version: str) -> None:
        self._manager = manager
        self._version = version
        self._connection: Gio.DBusConnection | None = None
        self._registration_id: int = 0
        self._active_scene_id = ""
        self._active_scene_name = ""
        self._monitor_layout: list[dict] = []

        self._node_info = Gio.DBusNodeInfo.new_for_xml(INTROSPECTION_XML)
        self._subscribe_events()

    def register(self, connection: Gio.DBusConnection) -> None:
        """Register the D-Bus object on the given connection."""
        self._connection = connection
        self._registration_id = connection.register_object(
            OBJECT_PATH,
            self._node_info.interfaces[0],
            self._on_method_call,
            self._on_get_property,
            None,  # set_property not needed (read-only)
        )
        log.info("D-Bus service registered at %s", OBJECT_PATH)

    def unregister(self) -> None:
        """Unregister the D-Bus object."""
        if self._connection and self._registration_id:
            self._connection.unregister_object(self._registration_id)
            self._registration_id = 0
            log.info("D-Bus service unregistered")

    # --- Method dispatch ---

    def _on_method_call(
        self,
        connection,
        sender,
        object_path,
        interface_name,
        method_name,
        parameters,
        invocation,
    ):
        try:
            if method_name == "GetPlays":
                result = self._handle_get_plays()
            elif method_name == "GetScenesForPlay":
                play_id = parameters.unpack()[0]
                result = self._handle_get_scenes_for_play(play_id)
            elif method_name == "GetActiveScene":
                result = self._handle_get_active_scene()
            elif method_name == "GetSceneStatus":
                scene_id = parameters.unpack()[0]
                result = self._handle_get_scene_status(scene_id)
            elif method_name == "LaunchScene":
                scene_id = parameters.unpack()[0]
                result = self._handle_launch_scene(scene_id)
            elif method_name == "StopScene":
                scene_id = parameters.unpack()[0]
                result = self._handle_stop_scene(scene_id)
            elif method_name == "SwitchToScene":
                scene_id = parameters.unpack()[0]
                result = self._handle_switch_to_scene(scene_id)
            elif method_name == "SetMonitorLayout":
                monitors = parameters.unpack()[0]
                result = self._handle_set_monitor_layout(monitors)
            elif method_name == "GetMonitorLayout":
                result = self._handle_get_monitor_layout()
            else:
                invocation.return_dbus_error(
                    "org.freedesktop.DBus.Error.UnknownMethod",
                    f"Unknown method: {method_name}",
                )
                return

            invocation.return_value(result)

        except Exception as e:
            log.error("D-Bus method %s failed: %s", method_name, e)
            invocation.return_dbus_error(
                f"{INTERFACE_NAME}.Error",
                str(e),
            )

    def _on_get_property(
        self,
        connection,
        sender,
        object_path,
        interface_name,
        property_name,
    ):
        if property_name == "ActiveSceneID":
            return GLib.Variant("s", self._active_scene_id)
        elif property_name == "Version":
            return GLib.Variant("s", self._version)
        return None

    # --- Method handlers ---

    def _handle_get_plays(self) -> GLib.Variant:
        plays = self._manager.plays.list_plays()
        return GLib.Variant("(aa{sv})", ([self._play_to_variant(p) for p in plays],))

    def _handle_get_scenes_for_play(self, play_id: str) -> GLib.Variant:
        scenes = self._manager.scenes.list_scenes(play_id=play_id)
        return GLib.Variant("(aa{sv})", ([self._scene_to_variant(s) for s in scenes],))

    def _handle_get_active_scene(self) -> GLib.Variant:
        return GLib.Variant("((ss))", ((self._active_scene_id, self._active_scene_name),))

    def _handle_get_scene_status(self, scene_id: str) -> GLib.Variant:
        scene = self._manager.scenes.get_scene(scene_id)
        return GLib.Variant("(a{sv})", (self._scene_to_variant(scene),))

    def _handle_launch_scene(self, scene_id: str) -> GLib.Variant:
        try:
            scene = self._manager.scenes.get_scene(scene_id)
            if scene.state not in (SceneState.STOPPED, SceneState.ERROR):
                return GLib.Variant("(b)", (False,))
            self._manager.launch_scene_async(scene_id)
            return GLib.Variant("(b)", (True,))
        except Exception as e:
            log.error("LaunchScene failed for %s: %s", scene_id, e)
            return GLib.Variant("(b)", (False,))

    def _handle_stop_scene(self, scene_id: str) -> GLib.Variant:
        try:
            scene = self._manager.scenes.get_scene(scene_id)
            if scene.state != SceneState.RUNNING:
                return GLib.Variant("(b)", (False,))
            self._manager.stop_scene_async(scene_id)
            return GLib.Variant("(b)", (True,))
        except Exception as e:
            log.error("StopScene failed for %s: %s", scene_id, e)
            return GLib.Variant("(b)", (False,))

    def _handle_switch_to_scene(self, scene_id: str) -> GLib.Variant:
        try:
            scene = self._manager.scenes.get_scene(scene_id)
            return GLib.Variant("(b)", (scene.state == SceneState.RUNNING,))
        except Exception:
            return GLib.Variant("(b)", (False,))

    def _handle_set_monitor_layout(self, monitors: list) -> GLib.Variant:
        """Store monitor layout pushed by the GNOME Shell extension."""
        self._monitor_layout = []
        for mon in monitors:
            entry = {}
            for key, variant in mon.items():
                entry[key] = variant
            self._monitor_layout.append(entry)
        log.info("Received monitor layout: %d monitors", len(self._monitor_layout))
        return GLib.Variant("(b)", (True,))

    def _handle_get_monitor_layout(self) -> GLib.Variant:
        """Return the cached monitor layout."""
        result = []
        for mon in self._monitor_layout:
            d = {}
            for key, value in mon.items():
                if isinstance(value, int):
                    d[key] = GLib.Variant("i", value)
                elif isinstance(value, str):
                    d[key] = GLib.Variant("s", value)
            result.append(d)
        return GLib.Variant("(aa{sv})", (result,))

    def emit_prepare_workspace(
        self, scene_id: str, scene_name: str, workspace_index: int = -1
    ) -> None:
        """Emit PrepareWorkspace signal to tell the extension to set up the workspace."""
        self._emit_signal(
            "PrepareWorkspace",
            GLib.Variant("(ssi)", (scene_id, scene_name, workspace_index)),
        )

    # --- Variant helpers ---

    def _play_to_variant(self, play: Play) -> dict:
        return {
            "id": GLib.Variant("s", play.id),
            "name": GLib.Variant("s", play.name),
            "order": GLib.Variant("i", play.order),
        }

    def _scene_to_variant(self, scene: Scene) -> dict:
        d = {
            "id": GLib.Variant("s", scene.id),
            "name": GLib.Variant("s", scene.name),
            "play_id": GLib.Variant("s", scene.play_id),
            "icon": GLib.Variant("s", scene.icon),
            "state": GLib.Variant("s", scene.state.value),
            "image": GLib.Variant("s", scene.image),
        }
        if scene.error_message:
            d["error_message"] = GLib.Variant("s", scene.error_message)
        return d

    # --- Event subscriptions ---

    def _subscribe_events(self) -> None:
        from core.podium_manager import EventType

        self._manager.subscribe(EventType.PLAYS_CHANGED, self._on_plays_changed)
        self._manager.subscribe(EventType.PLAY_CREATED, self._on_plays_changed)
        self._manager.subscribe(EventType.PLAY_DELETED, self._on_plays_changed)
        self._manager.subscribe(EventType.PLAY_UPDATED, self._on_plays_changed)
        self._manager.subscribe(EventType.SCENES_CHANGED, self._on_scenes_changed)
        self._manager.subscribe(EventType.SCENE_CREATED, self._on_scenes_changed)
        self._manager.subscribe(EventType.SCENE_DELETED, self._on_scenes_changed)
        self._manager.subscribe(EventType.SCENE_STATE_CHANGED, self._on_scene_state_changed)
        self._manager.subscribe(EventType.PREPARE_WORKSPACE, self._on_prepare_workspace)

    def _on_plays_changed(self, event, **kwargs) -> None:
        self._emit_signal("PlaysChanged", None)

    def _on_scenes_changed(self, event, **kwargs) -> None:
        scene = kwargs.get("scene")
        play_id = scene.play_id if scene else ""
        self._emit_signal("ScenesChanged", GLib.Variant("(s)", (play_id,)))

    def _on_prepare_workspace(self, event, **kwargs) -> None:
        scene = kwargs.get("scene")
        if scene is None:
            return
        workspace_index = kwargs.get("workspace_index", -1)
        self.emit_prepare_workspace(scene.id, scene.name, workspace_index)

    def _on_scene_state_changed(self, event, **kwargs) -> None:
        scene = kwargs.get("scene")
        if scene is None:
            return

        status_message = scene.error_message or ""
        self._emit_signal(
            "SceneStatusChanged",
            GLib.Variant("(sss)", (scene.id, scene.state.value, status_message)),
        )

        # Track active scene
        if scene.state == SceneState.RUNNING:
            self._active_scene_id = scene.id
            self._active_scene_name = scene.name
            self._emit_signal(
                "ActiveSceneChanged",
                GLib.Variant("(ss)", (scene.id, scene.name)),
            )
        elif scene.id == self._active_scene_id and scene.state in (
            SceneState.STOPPED,
            SceneState.ERROR,
        ):
            self._active_scene_id = ""
            self._active_scene_name = ""
            self._emit_signal(
                "ActiveSceneChanged",
                GLib.Variant("(ss)", ("", "")),
            )

    def _emit_signal(self, signal_name: str, parameters: GLib.Variant | None) -> None:
        """Emit a D-Bus signal on the main thread via GLib.idle_add."""
        if not self._connection:
            return

        def _do_emit():
            try:
                self._connection.emit_signal(
                    None,  # broadcast to all listeners
                    OBJECT_PATH,
                    INTERFACE_NAME,
                    signal_name,
                    parameters,
                )
            except Exception as e:
                log.error("Failed to emit signal %s: %s", signal_name, e)
            return GLib.SOURCE_REMOVE

        GLib.idle_add(_do_emit)
