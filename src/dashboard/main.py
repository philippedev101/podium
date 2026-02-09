# src/dashboard/main.py
import sys

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")

from gi.repository import Adw, Gio, Gtk  # noqa: E402

from core.dbus_service import DbusService  # noqa: E402
from core.exceptions import (  # noqa: E402
    DistroboxNotFound,
    IncompatibleDistroboxVersion,
    PodiumError,
    PodmanServiceUnavailable,
)
from core.log_config import LOG_FILE  # noqa: E402
from core.podium_manager import PodiumManager  # noqa: E402

# This import is now safe, because podium.in has already loaded the resources
from .window import PodiumWindow  # noqa: E402

_STARTUP_HELP = {
    PodmanServiceUnavailable: (
        "Podman Service Not Running",
        "The Podman socket is not available. Podium uses it to manage containers.",
        "Enable it with:\n<tt>systemctl --user enable --now podman.socket</tt>",
    ),
    DistroboxNotFound: (
        "Distrobox Not Found",
        "Distrobox is required but was not found on your system.",
        "Install it from your package manager or visit\nhttps://distrobox.it",
    ),
    IncompatibleDistroboxVersion: (
        "Distrobox Version Too Old",
        "The installed distrobox version is too old for Podium.",
        "Please upgrade distrobox to version 1.4.0 or later.",
    ),
}


class PodiumApplication(Adw.Application):
    """The main Podium application."""

    def __init__(self, version: str = "", **kwargs):
        super().__init__(application_id="io.github.philippedev101.Podium", **kwargs)
        self.connect("activate", self.on_activate)
        self._version = version
        self._manager: PodiumManager | None = None
        self._dbus_service: DbusService | None = None
        self._startup_error: PodiumError | None = None

    def on_activate(self, app):
        """The activate signal handler."""
        win = self.props.active_window
        if not win:
            if self._startup_error is not None:
                self._show_startup_error_dialog()
                return
            win = PodiumWindow(manager=self._manager, application=app)
        win.present()

    def _show_startup_error_dialog(self):
        """Show a modal dialog for a startup error, then quit."""
        error = self._startup_error
        heading, body, detail = _STARTUP_HELP.get(
            type(error),
            ("Startup Error", str(error), ""),
        )

        dialog = Adw.AlertDialog(heading=heading, body=body)
        if detail:
            label = Gtk.Label(label=detail, use_markup=True, wrap=True, selectable=True)
            label.add_css_class("body")
            dialog.set_extra_child(label)
        dialog.add_response("quit", "Quit")
        dialog.set_response_appearance("quit", Adw.ResponseAppearance.DESTRUCTIVE)
        dialog.connect("response", lambda d, r: self.quit())

        # Create a minimal window to present the dialog
        win = Adw.ApplicationWindow(application=self)
        win.set_default_size(1, 1)
        win.present()
        dialog.present(win)

    def _setup_actions(self):
        """Register application-level actions."""
        about_action = Gio.SimpleAction.new("about", None)
        about_action.connect("activate", self._on_about)
        self.add_action(about_action)

    def _on_about(self, action, param):
        """Show the About dialog with a View Logs button."""
        dialog = Adw.AboutDialog(
            application_name="Podium",
            application_icon="io.github.philippedev101.Podium",
            developer_name="Philippe",
            version=self._version or "0.1.0",
            comments="Manage containerized desktop environments with Podman and Distrobox.",
            website="https://github.com/philippedev101/podium",
            license_type=Gtk.License.GPL_3_0,
        )
        dialog.add_link("View Logs", f"file://{LOG_FILE}")
        dialog.present(self.props.active_window)

    def do_startup(self):
        """The startup signal handler."""
        Adw.Application.do_startup(self)
        self._setup_actions()

        self._manager = PodiumManager()
        try:
            self._manager.startup()
        except PodiumError as e:
            self._startup_error = e
            return

        self._dbus_service = DbusService(self._manager, self._version)
        connection = self.get_dbus_connection()
        if connection:
            self._dbus_service.register(connection)

    def do_shutdown(self):
        """The shutdown signal handler."""
        if self._dbus_service:
            self._dbus_service.unregister()
        if self._manager:
            self._manager.shutdown()
        Adw.Application.do_shutdown(self)


def main(version):
    """The application's entry point."""
    app = PodiumApplication(version=version)
    return app.run(sys.argv)
