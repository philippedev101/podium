"""Sidebar widget showing play/scene tree with selection signal."""

from __future__ import annotations

from typing import ClassVar

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")

from gi.repository import Adw, GObject, Gtk  # noqa: E402

from core.models import Play, Scene, SceneState  # noqa: E402

_STATE_ICONS = {
    SceneState.STOPPED: "media-playback-stop-symbolic",
    SceneState.STARTING: "content-loading-symbolic",
    SceneState.RUNNING: "media-playback-start-symbolic",
    SceneState.STOPPING: "content-loading-symbolic",
    SceneState.UPDATING: "emblem-synchronizing-symbolic",
    SceneState.ERROR: "dialog-error-symbolic",
}


@Gtk.Template(resource_path="/io/github/philippedev101/Podium/sidebar.ui")
class PodiumSidebar(Gtk.Box):
    """Play/scene tree sidebar. Emits scene-selected when user picks a scene."""

    __gtype_name__ = "PodiumSidebar"

    __gsignals__: ClassVar[dict] = {
        "scene-selected": (GObject.SignalFlags.RUN_FIRST, None, (str,)),
    }

    listbox = Gtk.Template.Child()

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self._manager = None
        self._scene_rows: dict[str, Adw.ActionRow] = {}
        self.listbox.connect("row-activated", self._on_row_activated)

    def set_manager(self, manager) -> None:
        self._manager = manager

    def populate(self, plays: list[Play], scenes: list[Scene]) -> None:
        """Rebuild the full sidebar tree."""
        self._scene_rows.clear()

        # Remove all existing children
        while True:
            row = self.listbox.get_row_at_index(0)
            if row is None:
                break
            self.listbox.remove(row)

        # "All Scenes" header
        all_row = Adw.ActionRow(title="All Scenes", icon_name="view-list-symbolic")
        all_row.scene_id = ""
        all_row.set_activatable(True)
        self.listbox.append(all_row)

        # Scenes without a play
        unassigned = [s for s in scenes if not s.play_id]
        for scene in unassigned:
            row = self._make_scene_row(scene)
            self.listbox.append(row)

        # Plays with their scenes
        scenes_by_play: dict[str, list[Scene]] = {}
        for s in scenes:
            if s.play_id:
                scenes_by_play.setdefault(s.play_id, []).append(s)

        for play in sorted(plays, key=lambda p: p.order):
            expander = Adw.ExpanderRow(title=play.name, icon_name="folder-symbolic")
            play_scenes = scenes_by_play.get(play.id, [])
            for scene in play_scenes:
                row = self._make_scene_row(scene)
                expander.add_row(row)
            self.listbox.append(expander)

    def _make_scene_row(self, scene: Scene) -> Adw.ActionRow:
        """Create an ActionRow for a scene with state icon."""
        row = Adw.ActionRow(title=scene.name)
        row.scene_id = scene.id
        row.set_activatable(True)

        icon_name = _STATE_ICONS.get(scene.state, "media-playback-stop-symbolic")
        icon = Gtk.Image(icon_name=icon_name)
        row.add_prefix(icon)
        row._state_icon = icon

        self._scene_rows[scene.id] = row
        return row

    def update_scene_state(self, scene_id: str, state: SceneState) -> None:
        """Update the state icon for a single scene row in-place."""
        row = self._scene_rows.get(scene_id)
        if row is None:
            return
        icon_name = _STATE_ICONS.get(state, "media-playback-stop-symbolic")
        row._state_icon.set_from_icon_name(icon_name)

    def _on_row_activated(self, listbox, row) -> None:
        """Handle row activation in the main listbox."""
        scene_id = getattr(row, "scene_id", None)
        if scene_id is not None:
            self.emit("scene-selected", scene_id)
