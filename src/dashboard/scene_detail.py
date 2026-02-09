"""Scene detail panel showing status, actions, apps, and resource stats."""

from __future__ import annotations

from typing import ClassVar

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")

from gi.repository import Adw, GLib, GObject, Gtk  # noqa: E402

from core.models import Scene, SceneState, WorkspaceMode  # noqa: E402

_WORKSPACE_LABELS = {
    WorkspaceMode.STATIC: "Static",
    WorkspaceMode.DYNAMIC_NEW: "Dynamic (New)",
    WorkspaceMode.DYNAMIC_REUSE: "Dynamic (Reuse)",
}


@Gtk.Template(resource_path="/io/github/philippedev101/Podium/scene_detail.ui")
class PodiumSceneDetail(Gtk.Box):
    """Detail panel for a single scene."""

    __gtype_name__ = "PodiumSceneDetail"

    __gsignals__: ClassVar[dict] = {
        "edit-scene": (GObject.SignalFlags.RUN_FIRST, None, (str,)),
        "delete-scene": (GObject.SignalFlags.RUN_FIRST, None, (str,)),
    }

    scene_name_label = Gtk.Template.Child()
    scene_image_label = Gtk.Template.Child()
    scene_icon = Gtk.Template.Child()
    start_stop_button = Gtk.Template.Child()
    switch_to_button = Gtk.Template.Child()
    edit_button = Gtk.Template.Child()
    delete_button = Gtk.Template.Child()
    state_label = Gtk.Template.Child()
    workspace_label = Gtk.Template.Child()
    resources_group = Gtk.Template.Child()
    cpu_bar = Gtk.Template.Child()
    cpu_label = Gtk.Template.Child()
    ram_bar = Gtk.Template.Child()
    ram_label = Gtk.Template.Child()
    apps_listbox = Gtk.Template.Child()

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self._manager = None
        self._scene: Scene | None = None
        self._stats_source_id: int = 0

        self.start_stop_button.connect("clicked", self._on_start_stop_clicked)
        self.edit_button.connect("clicked", self._on_edit_clicked)
        self.delete_button.connect("clicked", self._on_delete_clicked)

    def set_manager(self, manager) -> None:
        self._manager = manager

    def display_scene(self, scene: Scene) -> None:
        """Populate all fields for the given scene."""
        self._scene = scene

        self.scene_name_label.set_label(scene.name)
        self.scene_image_label.set_label(scene.image)
        self.scene_icon.set_from_icon_name(scene.icon)

        ws_label = _WORKSPACE_LABELS.get(scene.workspace.mode, "Dynamic (New)")
        if (
            scene.workspace.mode == WorkspaceMode.STATIC
            and scene.workspace.pinned_workspace is not None
        ):
            ws_label += f" (Workspace {scene.workspace.pinned_workspace})"
        self.workspace_label.set_label(ws_label)

        self._update_state_display(scene.state)
        self._populate_apps(scene)

    def update_state(self, scene_id: str, state: SceneState) -> None:
        """Update state display if this is the currently displayed scene."""
        if self._scene and self._scene.id == scene_id:
            self._scene.state = state
            self._update_state_display(state)

    def _update_state_display(self, state: SceneState) -> None:
        """Update button states and labels based on scene state."""
        self.state_label.set_label(state.value.capitalize())

        # Start/Stop button
        if state in (SceneState.STOPPED, SceneState.ERROR):
            self.start_stop_button.set_label("Start")
            self.start_stop_button.set_sensitive(True)
            ctx = self.start_stop_button.get_style_context()
            ctx.remove_class("destructive-action")
            ctx.add_class("suggested-action")
        elif state == SceneState.RUNNING:
            self.start_stop_button.set_label("Stop")
            self.start_stop_button.set_sensitive(True)
            ctx = self.start_stop_button.get_style_context()
            ctx.remove_class("suggested-action")
            ctx.add_class("destructive-action")
        else:
            self.start_stop_button.set_sensitive(False)

        # Switch To button: only when running
        self.switch_to_button.set_visible(state == SceneState.RUNNING)

        # Resources: visible when running
        show_resources = state == SceneState.RUNNING
        self.resources_group.set_visible(show_resources)

        # Stats polling
        if show_resources:
            self._start_stats_polling()
        else:
            self._stop_stats_polling()

    def _populate_apps(self, scene: Scene) -> None:
        """Rebuild the applications list."""
        while True:
            row = self.apps_listbox.get_row_at_index(0)
            if row is None:
                break
            self.apps_listbox.remove(row)

        if not scene.applications:
            row = Adw.ActionRow(title="No applications configured")
            row.set_sensitive(False)
            self.apps_listbox.append(row)
            return

        for app in scene.applications:
            row = Adw.ActionRow(title=app.id, subtitle=app.source.value)
            switch = Gtk.Switch(valign=Gtk.Align.CENTER, active=app.autolaunch)
            switch.connect("state-set", self._on_autolaunch_toggled, app.id)
            row.add_suffix(switch)
            self.apps_listbox.append(row)

    def _on_autolaunch_toggled(self, switch, state, app_id) -> None:
        if self._manager and self._scene:
            self._manager.scenes.toggle_autolaunch(self._scene.id, app_id)

    def _start_stats_polling(self) -> None:
        """Start polling container stats every 3 seconds."""
        self._stop_stats_polling()
        self._stats_source_id = GLib.timeout_add_seconds(3, self._poll_stats)

    def _stop_stats_polling(self) -> None:
        """Stop the stats polling timer."""
        if self._stats_source_id:
            GLib.source_remove(self._stats_source_id)
            self._stats_source_id = 0

    def _poll_stats(self) -> bool:
        """Fetch container stats and update the progress bars."""
        if not self._manager or not self._scene:
            return GLib.SOURCE_REMOVE

        if self._scene.state != SceneState.RUNNING:
            self._stats_source_id = 0
            return GLib.SOURCE_REMOVE

        try:
            stats = self._manager.engine.get_container_stats(self._scene.name)
            cpu_frac = min(stats.cpu_percent / 100.0, 1.0)
            self.cpu_bar.set_fraction(cpu_frac)
            self.cpu_label.set_label(f"{stats.cpu_percent:.0f}%")

            if stats.mem_limit_bytes > 0:
                mem_frac = min(stats.mem_usage_bytes / stats.mem_limit_bytes, 1.0)
            else:
                mem_frac = 0.0
            self.ram_bar.set_fraction(mem_frac)
            mem_mb = stats.mem_usage_bytes / (1024 * 1024)
            self.ram_label.set_label(f"{mem_mb:.0f} MB")
        except Exception:
            pass

        return GLib.SOURCE_CONTINUE

    def _on_start_stop_clicked(self, button) -> None:
        if not self._manager or not self._scene:
            return

        if self._scene.state in (SceneState.STOPPED, SceneState.ERROR):
            self._manager.launch_scene_async(self._scene.id)
        elif self._scene.state == SceneState.RUNNING:
            self._manager.stop_scene_async(self._scene.id)

    def _on_edit_clicked(self, button) -> None:
        if self._scene:
            self.emit("edit-scene", self._scene.id)

    def _on_delete_clicked(self, button) -> None:
        if self._scene:
            self.emit("delete-scene", self._scene.id)
