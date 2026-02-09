"""Polling-based config file watcher for detecting external edits."""

import contextlib
import os
import threading
from collections.abc import Callable
from pathlib import Path

from core.log_config import get_logger

log = get_logger("config_watcher")


class ConfigWatcher:
    """Watches scene config directories for file changes via polling.

    Monitors .ini and .json files in the scenes/ and metadata/ directories.
    When a change is detected (based on mtime), invokes the callback with
    the scene name.
    """

    def __init__(
        self,
        config_dir: str,
        callback: Callable[[str], None],
        poll_interval: float = 2.0,
    ) -> None:
        self._scenes_dir = os.path.join(config_dir, "scenes")
        self._metadata_dir = os.path.join(config_dir, "metadata")
        self._callback = callback
        self._poll_interval = poll_interval
        self._mtimes: dict[str, float] = {}
        self._thread: threading.Thread | None = None
        self._stop_event = threading.Event()

    def _scan_files(self) -> dict[str, float]:
        """Scan config directories and return path -> mtime mapping."""
        files: dict[str, float] = {}
        for directory in (self._scenes_dir, self._metadata_dir):
            if not os.path.isdir(directory):
                continue
            for entry in os.scandir(directory):
                if entry.is_file() and entry.name.endswith((".ini", ".json")):
                    with contextlib.suppress(OSError):
                        files[entry.path] = entry.stat().st_mtime
        return files

    def _extract_scene_name(self, filepath: str) -> str:
        """Extract scene name from a config file path."""
        return Path(filepath).stem

    def _poll_once(self) -> None:
        """Check for changes and invoke callbacks."""
        current = self._scan_files()
        changed_scenes: set[str] = set()

        # Check for modified or new files
        for path, mtime in current.items():
            old_mtime = self._mtimes.get(path)
            if old_mtime is None or mtime > old_mtime:
                scene_name = self._extract_scene_name(path)
                changed_scenes.add(scene_name)

        # Check for deleted files
        for path in set(self._mtimes) - set(current):
            scene_name = self._extract_scene_name(path)
            changed_scenes.add(scene_name)

        self._mtimes = current

        for scene_name in changed_scenes:
            try:
                self._callback(scene_name)
            except Exception as e:
                log.error("Error in watcher callback for '%s': %s", scene_name, e)

    def _run(self) -> None:
        """Background polling loop."""
        log.info("Config watcher started (interval=%.1fs)", self._poll_interval)
        # Take initial snapshot without triggering callbacks
        self._mtimes = self._scan_files()

        while not self._stop_event.is_set():
            self._stop_event.wait(self._poll_interval)
            if self._stop_event.is_set():
                break
            self._poll_once()

        log.info("Config watcher stopped")

    def start(self) -> None:
        """Start the background watcher thread."""
        if self._thread is not None and self._thread.is_alive():
            return
        self._stop_event.clear()
        self._thread = threading.Thread(target=self._run, daemon=True, name="config-watcher")
        self._thread.start()

    def stop(self) -> None:
        """Stop the background watcher thread."""
        self._stop_event.set()
        if self._thread is not None:
            self._thread.join(timeout=5)
            self._thread = None

    @property
    def is_running(self) -> bool:
        return self._thread is not None and self._thread.is_alive()
