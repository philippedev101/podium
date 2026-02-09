"""Grid view showing all scenes across all plays."""

from __future__ import annotations

from typing import ClassVar

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")

from gi.repository import GObject, Gtk  # noqa: E402

from core.models import Play, Scene, SceneState  # noqa: E402

_STATE_ICONS = {
    SceneState.STOPPED: "media-playback-stop-symbolic",
    SceneState.STARTING: "content-loading-symbolic",
    SceneState.RUNNING: "media-playback-start-symbolic",
    SceneState.STOPPING: "content-loading-symbolic",
    SceneState.UPDATING: "emblem-synchronizing-symbolic",
    SceneState.ERROR: "dialog-error-symbolic",
}

_STATE_CSS = {
    SceneState.RUNNING: "success",
    SceneState.STARTING: "accent",
    SceneState.STOPPING: "accent",
    SceneState.UPDATING: "accent",
    SceneState.ERROR: "error",
}


@Gtk.Template(resource_path="/io/github/philippedev101/Podium/all_scenes_view.ui")
class PodiumAllScenesView(Gtk.Box):
    """Grid of scene cards. Emits scene-activated when a card is clicked."""

    __gtype_name__ = "PodiumAllScenesView"

    __gsignals__: ClassVar[dict] = {
        "scene-activated": (GObject.SignalFlags.RUN_FIRST, None, (str,)),
    }

    flow_box = Gtk.Template.Child()
    empty_page = Gtk.Template.Child()

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self._manager = None
        self._cards: dict[str, dict] = {}  # scene_id -> {child, icon, state_label}
        self.flow_box.connect("child-activated", self._on_child_activated)

    def set_manager(self, manager) -> None:
        self._manager = manager

    def populate(self, scenes: list[Scene], plays: list[Play]) -> None:
        """Rebuild the grid from a full list of scenes."""
        self._cards.clear()

        # Clear existing children
        while True:
            child = self.flow_box.get_first_child()
            if child is None:
                break
            self.flow_box.remove(child)

        # Build play name lookup
        play_names = {p.id: p.name for p in plays}

        if not scenes:
            self.flow_box.set_visible(False)
            self.empty_page.set_visible(True)
            return

        self.flow_box.set_visible(True)
        self.empty_page.set_visible(False)

        for scene in sorted(scenes, key=lambda s: s.name.lower()):
            card = self._make_card(scene, play_names.get(scene.play_id, ""))
            self.flow_box.append(card)

    def update_scene_state(self, scene_id: str, state: SceneState) -> None:
        """Update a single card's state indicator."""
        card_data = self._cards.get(scene_id)
        if card_data is None:
            return

        icon_name = _STATE_ICONS.get(state, "media-playback-stop-symbolic")
        card_data["icon"].set_from_icon_name(icon_name)
        card_data["state_label"].set_label(state.value.capitalize())

        # Update CSS class for state color
        for css_class in ("success", "accent", "error"):
            card_data["state_label"].remove_css_class(css_class)
        css = _STATE_CSS.get(state)
        if css:
            card_data["state_label"].add_css_class(css)

    def _make_card(self, scene: Scene, play_name: str) -> Gtk.FlowBoxChild:
        """Create a card widget for a scene."""
        child = Gtk.FlowBoxChild()
        child.scene_id = scene.id

        frame = Gtk.Frame()
        frame.add_css_class("card")

        box = Gtk.Box(
            orientation=Gtk.Orientation.VERTICAL,
            spacing=8,
            margin_top=16,
            margin_bottom=16,
            margin_start=16,
            margin_end=16,
        )

        # Header row: icon + state icon
        header = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)

        scene_icon = Gtk.Image(icon_name=scene.icon, pixel_size=32)
        header.append(scene_icon)

        # Spacer
        spacer = Gtk.Box(hexpand=True)
        header.append(spacer)

        state_icon = Gtk.Image(
            icon_name=_STATE_ICONS.get(scene.state, "media-playback-stop-symbolic"),
            pixel_size=16,
        )
        header.append(state_icon)

        box.append(header)

        # Scene name
        name_label = Gtk.Label(
            label=scene.name,
            halign=Gtk.Align.START,
            ellipsize=3,  # PANGO_ELLIPSIZE_END
        )
        name_label.add_css_class("title-4")
        box.append(name_label)

        # Play name (secondary)
        if play_name:
            play_label = Gtk.Label(label=play_name, halign=Gtk.Align.START, ellipsize=3)
            play_label.add_css_class("dim-label")
            box.append(play_label)

        # State text
        state_label = Gtk.Label(
            label=scene.state.value.capitalize(),
            halign=Gtk.Align.START,
        )
        state_label.add_css_class("caption")
        css = _STATE_CSS.get(scene.state)
        if css:
            state_label.add_css_class(css)
        box.append(state_label)

        frame.set_child(box)
        child.set_child(frame)

        self._cards[scene.id] = {
            "child": child,
            "icon": state_icon,
            "state_label": state_label,
        }

        return child

    def _on_child_activated(self, flow_box, child) -> None:
        scene_id = getattr(child, "scene_id", None)
        if scene_id:
            self.emit("scene-activated", scene_id)
