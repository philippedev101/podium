"""Dialog for browsing the built-in application catalog."""

from __future__ import annotations

from typing import ClassVar

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")

from gi.repository import Adw, GObject, Gtk  # noqa: E402

from core.app_catalog import list_categories, search_catalog  # noqa: E402


@Gtk.Template(resource_path="/io/github/philippedev101/Podium/app_catalog_dialog.ui")
class PodiumAppCatalogDialog(Adw.Window):
    """Browsable catalog of applications with search and category filtering."""

    __gtype_name__ = "PodiumAppCatalogDialog"

    __gsignals__: ClassVar[dict] = {
        "app-selected": (GObject.SignalFlags.RUN_FIRST, None, (str, str)),
    }

    search_entry = Gtk.Template.Child()
    category_box = Gtk.Template.Child()
    results_listbox = Gtk.Template.Child()
    empty_page = Gtk.Template.Child()
    close_button = Gtk.Template.Child()

    def __init__(self, existing_app_ids: set[str] | None = None, **kwargs):
        super().__init__(**kwargs)
        self._existing_app_ids = existing_app_ids or set()
        self._active_category: str | None = None
        self._category_buttons: dict[str, Gtk.ToggleButton] = {}

        self.close_button.connect("clicked", lambda _: self.close())
        self.search_entry.connect("search-changed", self._on_search_changed)

        self._build_category_chips()
        self._refresh_results()

    def _build_category_chips(self) -> None:
        """Create toggle buttons for each category."""
        # "All" chip
        all_btn = Gtk.ToggleButton(label="All", active=True)
        all_btn.add_css_class("pill")
        all_btn.connect("toggled", self._on_category_toggled, None)
        self.category_box.append(all_btn)
        self._category_buttons["__all__"] = all_btn

        for cat in list_categories():
            btn = Gtk.ToggleButton(label=cat.capitalize())
            btn.add_css_class("pill")
            btn.connect("toggled", self._on_category_toggled, cat)
            self.category_box.append(btn)
            self._category_buttons[cat] = btn

    def _on_category_toggled(self, button: Gtk.ToggleButton, category: str | None) -> None:
        """Handle category chip toggle — enforce radio-like behavior."""
        if not button.get_active():
            # Don't allow deselecting the current category (must have one active)
            button.set_active(True)
            return

        # Deactivate all other buttons
        for key, btn in self._category_buttons.items():
            target_key = "__all__" if category is None else category
            if key != target_key:
                btn.handler_block_by_func(self._on_category_toggled)
                btn.set_active(False)
                btn.handler_unblock_by_func(self._on_category_toggled)

        self._active_category = category
        self._refresh_results()

    def _on_search_changed(self, entry: Gtk.SearchEntry) -> None:
        self._refresh_results()

    def _refresh_results(self) -> None:
        """Rebuild the results list based on current search and category filter."""
        # Clear existing rows
        while True:
            child = self.results_listbox.get_first_child()
            if child is None:
                break
            self.results_listbox.remove(child)

        query = self.search_entry.get_text().strip()
        entries = search_catalog(
            query=query,
            category_filter=self._active_category,
        )

        if not entries:
            self.results_listbox.set_visible(False)
            self.empty_page.set_visible(True)
            return

        self.results_listbox.set_visible(True)
        self.empty_page.set_visible(False)

        for entry in entries:
            row = Adw.ActionRow(
                title=entry.name,
                subtitle=entry.description,
            )
            row.add_prefix(Gtk.Image(icon_name=entry.icon, pixel_size=32))

            # Source badge
            source_label = Gtk.Label(
                label=entry.source.value.upper(),
                valign=Gtk.Align.CENTER,
            )
            source_label.add_css_class("caption")
            source_label.add_css_class("dim-label")
            row.add_suffix(source_label)

            already_added = entry.id in self._existing_app_ids
            add_btn = Gtk.Button(
                icon_name="list-add-symbolic" if not already_added else "object-select-symbolic",
                valign=Gtk.Align.CENTER,
                sensitive=not already_added,
                tooltip_text="Already added" if already_added else "Add to scene",
            )
            add_btn.add_css_class("flat")
            add_btn.connect("clicked", self._on_add_clicked, entry.id, entry.source.value)
            row.add_suffix(add_btn)

            self.results_listbox.append(row)

    def _on_add_clicked(self, button: Gtk.Button, app_id: str, source: str) -> None:
        self.emit("app-selected", app_id, source)
        self.close()
