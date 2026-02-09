"""Main application window with split view, sidebar, and scene detail."""

from gi.repository import Adw, Gtk

from core.podium_manager import EventType, PodiumManager

from .all_scenes_view import PodiumAllScenesView  # noqa: F401
from .event_bridge import EventBridge
from .scene_config_dialog import PodiumSceneConfigDialog
from .scene_detail import PodiumSceneDetail  # noqa: F401

# Import widget modules before the template class so their GTypes are registered
from .sidebar import PodiumSidebar  # noqa: F401


@Gtk.Template(resource_path="/io/github/philippedev101/Podium/window.ui")
class PodiumWindow(Adw.ApplicationWindow):
    """Main Podium window with NavigationSplitView."""

    __gtype_name__ = "PodiumWindow"

    split_view = Gtk.Template.Child()
    sidebar = Gtk.Template.Child()
    scene_detail = Gtk.Template.Child()
    content_stack = Gtk.Template.Child()
    toast_overlay = Gtk.Template.Child()
    new_play_button = Gtk.Template.Child()
    new_scene_button = Gtk.Template.Child()
    all_scenes_view = Gtk.Template.Child()
    welcome_create_button = Gtk.Template.Child()

    def __init__(self, manager: PodiumManager, **kwargs):
        super().__init__(**kwargs)
        self._manager = manager

        # Wire up child widgets
        self.sidebar.set_manager(manager)
        self.scene_detail.set_manager(manager)
        self.all_scenes_view.set_manager(manager)

        # Event bridge: PodiumManager events → GLib main loop
        self._bridge = EventBridge(manager)
        self._bridge.connect(EventType.SCENES_CHANGED, self._on_scenes_changed)
        self._bridge.connect(EventType.PLAYS_CHANGED, self._on_plays_changed)
        self._bridge.connect(EventType.SCENE_STATE_CHANGED, self._on_scene_state_changed)
        self._bridge.connect(EventType.ERROR_OCCURRED, self._on_error_occurred)
        self._bridge.start()

        # Sidebar signals
        self.sidebar.connect("scene-selected", self._on_scene_selected)

        # Header bar buttons
        self.new_play_button.connect("clicked", self._on_new_play_clicked)
        self.new_scene_button.connect("clicked", self._on_new_scene_clicked)
        self.welcome_create_button.connect("clicked", self._on_new_scene_clicked)

        # Scene detail signals
        self.scene_detail.connect("edit-scene", self._on_edit_scene)
        self.scene_detail.connect("delete-scene", self._on_delete_scene)

        # All Scenes view: clicking a card selects that scene
        self.all_scenes_view.connect("scene-activated", self._on_all_scenes_activated)

        # Initial sidebar population
        self._refresh_sidebar()

    def _refresh_sidebar(self) -> None:
        """Rebuild the sidebar tree from current manager state."""
        plays = self._manager.plays.list_plays()
        scenes = self._manager.scenes.list_scenes()
        self.sidebar.populate(plays, scenes)

    # --- Event bridge callbacks (run on main thread) ---

    def _on_scenes_changed(self, **kwargs) -> None:
        self._refresh_sidebar()
        if self.content_stack.get_visible_child_name() == "all_scenes":
            plays = self._manager.plays.list_plays()
            scenes = self._manager.scenes.list_scenes()
            self.all_scenes_view.populate(scenes, plays)

    def _on_plays_changed(self, **kwargs) -> None:
        self._refresh_sidebar()

    def _on_scene_state_changed(self, **kwargs) -> None:
        scene = kwargs.get("scene")
        if scene:
            self.sidebar.update_scene_state(scene.id, scene.state)
            self.scene_detail.update_state(scene.id, scene.state)
            self.all_scenes_view.update_scene_state(scene.id, scene.state)

    def _on_error_occurred(self, **kwargs) -> None:
        error = kwargs.get("error")
        scene = kwargs.get("scene")
        if error:
            heading = "Error"
            if scene:
                heading = f"Error in '{scene.name}'"
            dialog = Adw.AlertDialog(heading=heading, body=str(error))
            dialog.add_response("dismiss", "Dismiss")
            dialog.present(self)

    # --- Sidebar selection ---

    def _on_all_scenes_activated(self, view, scene_id: str) -> None:
        """Handle clicking a card in the All Scenes grid."""
        self._on_scene_selected(self.sidebar, scene_id)

    def _on_scene_selected(self, sidebar, scene_id: str) -> None:
        if not scene_id:
            # "All Scenes" row — show the grid view
            plays = self._manager.plays.list_plays()
            scenes = self._manager.scenes.list_scenes()
            self.all_scenes_view.populate(scenes, plays)
            self.content_stack.set_visible_child_name("all_scenes")
            self.split_view.set_show_content(True)
            return

        try:
            scene = self._manager.scenes.get_scene(scene_id)
            self.scene_detail.display_scene(scene)
            self.content_stack.set_visible_child_name("detail")
            self.split_view.set_show_content(True)
        except Exception:
            self.content_stack.set_visible_child_name("welcome")

    # --- New Play dialog ---

    def _on_new_play_clicked(self, button) -> None:
        dialog = Adw.AlertDialog(
            heading="New Play",
            body="Enter a name for the new play:",
        )
        dialog.add_response("cancel", "Cancel")
        dialog.add_response("create", "Create")
        dialog.set_response_appearance("create", Adw.ResponseAppearance.SUGGESTED)

        entry = Gtk.Entry(placeholder_text="Play name")
        entry.add_css_class("frame")
        dialog.set_extra_child(entry)

        # Allow Enter to submit
        entry.connect("activate", lambda e: dialog.response("create"))

        dialog.connect("response", self._on_new_play_response, entry)
        dialog.present(self)

    def _on_new_play_response(self, dialog, response, entry) -> None:
        if response == "create":
            name = entry.get_text().strip()
            if name:
                try:
                    self._manager.create_play(name)
                except Exception as e:
                    toast = Adw.Toast(title=str(e))
                    self.toast_overlay.add_toast(toast)

    # --- New/Edit Scene dialog ---

    def _on_new_scene_clicked(self, button) -> None:
        self._open_scene_config_dialog(None)

    def _on_edit_scene(self, detail, scene_id: str) -> None:
        try:
            scene = self._manager.scenes.get_scene(scene_id)
            self._open_scene_config_dialog(scene)
        except Exception:
            pass

    def _open_scene_config_dialog(self, scene) -> None:
        dialog = PodiumSceneConfigDialog(
            manager=self._manager,
            scene=scene,
            transient_for=self,
        )
        dialog.connect("scene-saved", self._on_scene_saved)
        dialog.present()

    def _on_scene_saved(self, dialog, scene_id: str) -> None:
        self._refresh_sidebar()
        try:
            scene = self._manager.scenes.get_scene(scene_id)
            self.scene_detail.display_scene(scene)
            self.content_stack.set_visible_child_name("detail")
        except Exception:
            pass

    # --- Delete scene ---

    def _on_delete_scene(self, detail, scene_id: str) -> None:
        try:
            scene = self._manager.scenes.get_scene(scene_id)
        except Exception:
            return

        dialog = Adw.AlertDialog(
            heading="Delete Scene?",
            body=f'Are you sure you want to delete "{scene.name}"? This cannot be undone.',
        )

        # Checkboxes for optional cleanup actions
        options_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        options_box.set_margin_top(8)

        delete_container_check = Gtk.CheckButton(label="Also delete the Podman container")
        options_box.append(delete_container_check)

        dialog.set_extra_child(options_box)

        dialog.add_response("cancel", "Cancel")
        dialog.add_response("delete", "Delete")
        dialog.set_response_appearance("delete", Adw.ResponseAppearance.DESTRUCTIVE)
        dialog.connect(
            "response",
            self._on_delete_scene_response,
            scene_id,
            delete_container_check,
        )
        dialog.present(self)

    def _on_delete_scene_response(self, dialog, response, scene_id, delete_container_check) -> None:
        if response == "delete":
            try:
                delete_container = delete_container_check.get_active()
                self._manager.delete_scene(scene_id, delete_container=delete_container)
                self.content_stack.set_visible_child_name("welcome")
            except Exception as e:
                toast = Adw.Toast(title=str(e))
                self.toast_overlay.add_toast(toast)
