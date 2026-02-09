"""Configuration dialog for creating and editing scenes."""

from __future__ import annotations

from typing import ClassVar

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")

from gi.repository import Adw, GObject, Gtk  # noqa: E402

from core.models import Application, Scene, WorkspaceConfig, WorkspaceMode  # noqa: E402

from .app_catalog_dialog import PodiumAppCatalogDialog  # noqa: E402

_WORKSPACE_MODES = [
    (WorkspaceMode.DYNAMIC_NEW, "Dynamic (New)"),
    (WorkspaceMode.DYNAMIC_REUSE, "Dynamic (Reuse)"),
    (WorkspaceMode.STATIC, "Static"),
]


@Gtk.Template(resource_path="/io/github/philippedev101/Podium/scene_config_dialog.ui")
class PodiumSceneConfigDialog(Adw.Window):
    """Dialog for creating or editing a scene."""

    __gtype_name__ = "PodiumSceneConfigDialog"

    __gsignals__: ClassVar[dict] = {
        "scene-saved": (GObject.SignalFlags.RUN_FIRST, None, (str,)),
    }

    name_entry = Gtk.Template.Child()
    play_combo = Gtk.Template.Child()
    image_entry = Gtk.Template.Child()
    icon_entry = Gtk.Template.Child()
    apps_listbox = Gtk.Template.Child()
    add_app_button = Gtk.Template.Child()
    browse_catalog_button = Gtk.Template.Child()
    env_listbox = Gtk.Template.Child()
    add_env_button = Gtk.Template.Child()
    workspace_mode_combo = Gtk.Template.Child()
    pinned_workspace_spin = Gtk.Template.Child()
    volumes_textview = Gtk.Template.Child()
    init_hooks_textview = Gtk.Template.Child()
    cancel_button = Gtk.Template.Child()
    save_button = Gtk.Template.Child()

    def __init__(self, manager, scene: Scene | None = None, **kwargs):
        super().__init__(**kwargs)
        self._manager = manager
        self._scene = scene
        self._editing = scene is not None
        self._play_ids: list[str] = []
        self._app_rows: list[dict] = []
        self._env_rows: list[dict] = []

        self.set_title("Edit Scene" if self._editing else "New Scene")

        self.cancel_button.connect("clicked", lambda _: self.close())
        self.save_button.connect("clicked", self._on_save_clicked)
        self.add_app_button.connect("clicked", self._on_add_app_clicked)
        self.browse_catalog_button.connect("clicked", self._on_browse_catalog_clicked)
        self.add_env_button.connect("clicked", self._on_add_env_clicked)

        self._setup_play_combo()
        self._setup_workspace_mode_combo()

        if self._editing:
            self._populate_from_scene(scene)
        else:
            self.image_entry.set_text("ubuntu:24.04")
            self.icon_entry.set_text("application-x-executable")

    def _setup_play_combo(self) -> None:
        """Populate the play combo row."""
        plays = self._manager.plays.list_plays()
        labels = ["(None)"] + [p.name for p in plays]
        self._play_ids = [""] + [p.id for p in plays]

        model = Gtk.StringList()
        for label in labels:
            model.append(label)
        self.play_combo.set_model(model)

    def _setup_workspace_mode_combo(self) -> None:
        """Populate the workspace mode combo."""
        model = Gtk.StringList()
        for _, label in _WORKSPACE_MODES:
            model.append(label)
        self.workspace_mode_combo.set_model(model)
        self.workspace_mode_combo.connect("notify::selected", self._on_workspace_mode_changed)

    def _on_workspace_mode_changed(self, combo, pspec) -> None:
        """Show/hide pinned workspace spin based on selected mode."""
        idx = combo.get_selected()
        mode = (
            _WORKSPACE_MODES[idx][0] if idx < len(_WORKSPACE_MODES) else WorkspaceMode.DYNAMIC_NEW
        )
        self.pinned_workspace_spin.set_visible(mode == WorkspaceMode.STATIC)

    def _populate_from_scene(self, scene: Scene) -> None:
        """Fill all form fields from an existing scene."""
        self.name_entry.set_text(scene.name)
        self.image_entry.set_text(scene.image)
        self.icon_entry.set_text(scene.icon)

        # Select play
        if scene.play_id in self._play_ids:
            self.play_combo.set_selected(self._play_ids.index(scene.play_id))

        # Workspace mode
        for i, (mode, _) in enumerate(_WORKSPACE_MODES):
            if mode == scene.workspace.mode:
                self.workspace_mode_combo.set_selected(i)
                break

        if scene.workspace.pinned_workspace is not None:
            self.pinned_workspace_spin.set_value(scene.workspace.pinned_workspace)

        # Applications
        for app in scene.applications:
            self._add_app_row(app.id, app.autolaunch)

        # Environment variables
        for key, value in scene.environment_variables.items():
            self._add_env_row(key, value)

        # Volumes
        if scene.volumes:
            buf = self.volumes_textview.get_buffer()
            buf.set_text("\n".join(scene.volumes))

        # Init hooks
        if scene.init_hooks:
            buf = self.init_hooks_textview.get_buffer()
            buf.set_text("\n".join(scene.init_hooks))

    def _on_browse_catalog_clicked(self, button) -> None:
        existing_ids = {rd["entry"].get_text().strip() for rd in self._app_rows}
        existing_ids.discard("")
        dialog = PodiumAppCatalogDialog(
            existing_app_ids=existing_ids,
            transient_for=self,
        )
        dialog.connect("app-selected", self._on_catalog_app_selected)
        dialog.present()

    def _on_catalog_app_selected(self, dialog, app_id: str, source: str) -> None:
        self._add_app_row(app_id, True)

    def _on_add_app_clicked(self, button) -> None:
        self._add_app_row("", True)

    def _add_app_row(self, app_id: str, autolaunch: bool) -> None:
        """Add an application row to the apps listbox."""
        row = Adw.ActionRow()

        entry = Gtk.Entry(
            text=app_id,
            placeholder_text="e.g. firefox",
            valign=Gtk.Align.CENTER,
            hexpand=True,
        )
        row.add_suffix(entry)

        switch = Gtk.Switch(valign=Gtk.Align.CENTER, active=autolaunch, tooltip_text="Autolaunch")
        row.add_suffix(switch)

        remove_btn = Gtk.Button(
            icon_name="list-remove-symbolic",
            valign=Gtk.Align.CENTER,
            tooltip_text="Remove",
        )
        remove_btn.add_css_class("flat")
        row.add_suffix(remove_btn)

        row_data = {"row": row, "entry": entry, "switch": switch}
        self._app_rows.append(row_data)
        remove_btn.connect("clicked", self._on_remove_app_row, row_data)
        self.apps_listbox.append(row)

    def _on_remove_app_row(self, button, row_data) -> None:
        self.apps_listbox.remove(row_data["row"])
        self._app_rows.remove(row_data)

    def _on_add_env_clicked(self, button) -> None:
        self._add_env_row("", "")

    def _add_env_row(self, key: str, value: str) -> None:
        """Add an environment variable row."""
        row = Adw.ActionRow()

        key_entry = Gtk.Entry(
            text=key,
            placeholder_text="KEY",
            valign=Gtk.Align.CENTER,
            width_chars=15,
        )
        row.add_suffix(key_entry)

        sep = Gtk.Label(label="=", valign=Gtk.Align.CENTER)
        row.add_suffix(sep)

        val_entry = Gtk.Entry(
            text=value,
            placeholder_text="value",
            valign=Gtk.Align.CENTER,
            hexpand=True,
        )
        row.add_suffix(val_entry)

        remove_btn = Gtk.Button(
            icon_name="list-remove-symbolic",
            valign=Gtk.Align.CENTER,
            tooltip_text="Remove",
        )
        remove_btn.add_css_class("flat")
        row.add_suffix(remove_btn)

        row_data = {"row": row, "key_entry": key_entry, "val_entry": val_entry}
        self._env_rows.append(row_data)
        remove_btn.connect("clicked", self._on_remove_env_row, row_data)
        self.env_listbox.append(row)

    def _on_remove_env_row(self, button, row_data) -> None:
        self.env_listbox.remove(row_data["row"])
        self._env_rows.remove(row_data)

    def _collect_form_data(self) -> dict:
        """Gather all form data into a dict."""
        name = self.name_entry.get_text().strip()
        image = self.image_entry.get_text().strip() or "ubuntu:24.04"
        icon = self.icon_entry.get_text().strip() or "application-x-executable"

        play_idx = self.play_combo.get_selected()
        play_id = self._play_ids[play_idx] if play_idx < len(self._play_ids) else ""

        # Applications
        apps = []
        for rd in self._app_rows:
            app_id = rd["entry"].get_text().strip()
            if app_id:
                apps.append(Application(id=app_id, autolaunch=rd["switch"].get_active()))

        # Environment
        env = {}
        for rd in self._env_rows:
            k = rd["key_entry"].get_text().strip()
            v = rd["val_entry"].get_text().strip()
            if k:
                env[k] = v

        # Workspace
        ws_idx = self.workspace_mode_combo.get_selected()
        ws_mode = (
            _WORKSPACE_MODES[ws_idx][0]
            if ws_idx < len(_WORKSPACE_MODES)
            else WorkspaceMode.DYNAMIC_NEW
        )
        pinned = None
        if ws_mode == WorkspaceMode.STATIC:
            pinned = int(self.pinned_workspace_spin.get_value())
        workspace = WorkspaceConfig(mode=ws_mode, pinned_workspace=pinned)

        # Volumes
        buf = self.volumes_textview.get_buffer()
        volumes_text = buf.get_text(buf.get_start_iter(), buf.get_end_iter(), False)
        volumes = [line.strip() for line in volumes_text.splitlines() if line.strip()]

        # Init hooks
        buf = self.init_hooks_textview.get_buffer()
        hooks_text = buf.get_text(buf.get_start_iter(), buf.get_end_iter(), False)
        init_hooks = [line.strip() for line in hooks_text.splitlines() if line.strip()]

        return {
            "name": name,
            "image": image,
            "icon": icon,
            "play_id": play_id,
            "applications": apps,
            "environment_variables": env,
            "workspace": workspace,
            "volumes": volumes,
            "init_hooks": init_hooks,
        }

    def _on_save_clicked(self, button) -> None:
        data = self._collect_form_data()

        if not data["name"]:
            _toast = Adw.Toast(title="Scene name cannot be empty")
            # We can't easily add toast overlay inside the dialog, so just return
            return

        try:
            if self._editing:
                scene = self._scene
                scene.name = data["name"]
                scene.image = data["image"]
                scene.icon = data["icon"]
                scene.play_id = data["play_id"]
                scene.applications = data["applications"]
                scene.environment_variables = data["environment_variables"]
                scene.workspace = data["workspace"]
                scene.volumes = data["volumes"]
                scene.init_hooks = data["init_hooks"]
                scene.has_pending_changes = True
                self._manager.update_scene(scene)
                self.emit("scene-saved", scene.id)
            else:
                scene = self._manager.create_scene(data["name"], data["play_id"], data["image"])
                scene.icon = data["icon"]
                scene.applications = data["applications"]
                scene.environment_variables = data["environment_variables"]
                scene.workspace = data["workspace"]
                scene.volumes = data["volumes"]
                scene.init_hooks = data["init_hooks"]
                self._manager.update_scene(scene)
                self.emit("scene-saved", scene.id)

            self.close()
        except Exception as e:
            # Show error inline — minimal approach
            self.set_title(f"Error: {e}")
