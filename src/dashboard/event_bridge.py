"""Thread-safe bridge from PodiumManager events to GLib main loop."""

from gi.repository import GLib

from core.podium_manager import EventType


class EventBridge:
    """Subscribes to PodiumManager events and re-dispatches them on the main thread.

    PodiumManager events fire on background threads. GTK widgets must only be
    touched from the main thread. This bridge uses GLib.idle_add() to marshal
    each event callback onto the GLib main loop.
    """

    def __init__(self, manager) -> None:
        self._manager = manager
        self._callbacks: dict[EventType, list] = {}

    def connect(self, event_type: EventType, callback) -> None:
        """Register a callback to be invoked on the main thread for event_type."""
        if event_type not in self._callbacks:
            self._callbacks[event_type] = []
        self._callbacks[event_type].append(callback)

    def start(self) -> None:
        """Subscribe to all event types that have registered callbacks."""
        for event_type in self._callbacks:
            self._manager.subscribe(event_type, self._make_handler(event_type))

    def _make_handler(self, event_type: EventType):
        """Create a thread-safe handler that dispatches via GLib.idle_add."""

        def handler(_event, **kwargs):
            frozen = dict(kwargs)

            def dispatch():
                for cb in self._callbacks.get(event_type, []):
                    cb(**frozen)
                return GLib.SOURCE_REMOVE

            GLib.idle_add(dispatch)

        return handler
