# src/dashboard/main.py
import sys

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")

from gi.repository import Adw  # noqa: E402

from core.dbus_service import DbusService  # noqa: E402
from core.podium_manager import PodiumManager  # noqa: E402

# This import is now safe, because podium.in has already loaded the resources
from .window import PodiumWindow  # noqa: E402


class PodiumApplication(Adw.Application):
    """The main Podium application."""

    def __init__(self, version: str = "", **kwargs):
        super().__init__(application_id="io.github.philippedev101.Podium", **kwargs)
        self.connect("activate", self.on_activate)
        self._version = version
        self._manager: PodiumManager | None = None
        self._dbus_service: DbusService | None = None

    def on_activate(self, app):
        """The activate signal handler."""
        win = self.props.active_window
        if not win:
            win = PodiumWindow(manager=self._manager, application=app)
        win.present()

    def do_startup(self):
        """The startup signal handler."""
        Adw.Application.do_startup(self)

        self._manager = PodiumManager()
        self._manager.startup()

        self._dbus_service = DbusService(self._manager, self._version)
        connection = self.get_dbus_connection()
        if connection:
            self._dbus_service.register(connection)

    def do_shutdown(self):
        """The shutdown signal handler."""
        if self._dbus_service:
            self._dbus_service.unregister()
        Adw.Application.do_shutdown(self)


def main(version):
    """The application's entry point."""
    app = PodiumApplication(version=version)
    return app.run(sys.argv)
