# src/dashboard/main.py
import sys
import gi

gi.require_version('Gtk', '4.0')
gi.require_version('Adw', '1')

from gi.repository import Adw, Gio
# This import is now safe, because podium.in has already loaded the resources
from .window import PodiumWindow

class PodiumApplication(Adw.Application):
    """The main Podium application."""

    def __init__(self, **kwargs):
        super().__init__(application_id='io.github.philippedev101.Podium', **kwargs)
        self.connect('activate', self.on_activate)

    def on_activate(self, app):
        """The activate signal handler."""
        win = self.props.active_window
        if not win:
            win = PodiumWindow(application=app)
        win.present()

    def do_startup(self):
        """The startup signal handler."""
        Adw.Application.do_startup(self)


def main(version):
    """The application's entry point."""
    app = PodiumApplication()
    return app.run(sys.argv)
