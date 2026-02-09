"""Tests for core.config_watcher — polling-based config file change detection."""

import os
import time

import pytest

from core.config_watcher import ConfigWatcher


@pytest.fixture
def config_dir(tmp_path):
    """Config directory with scenes/ and metadata/ subdirs."""
    (tmp_path / "scenes").mkdir()
    (tmp_path / "metadata").mkdir()
    return str(tmp_path)


@pytest.fixture
def changes():
    """Shared list to collect change callbacks."""
    return []


@pytest.fixture
def watcher(config_dir, changes):
    """ConfigWatcher with fast polling and a callback that records changes."""
    w = ConfigWatcher(
        config_dir=config_dir,
        callback=lambda name: changes.append(name),
        poll_interval=0.05,
    )
    yield w
    w.stop()


class TestScanFiles:
    def test_missing_directory_skipped(self, tmp_path, changes):
        """When a watched directory doesn't exist, it's skipped gracefully."""
        # Point to a non-existent config dir
        w = ConfigWatcher(
            config_dir=str(tmp_path / "nonexistent"),
            callback=lambda name: changes.append(name),
            poll_interval=0.05,
        )
        files = w._scan_files()
        assert files == {}

    def test_empty_dirs(self, watcher):
        files = watcher._scan_files()
        assert files == {}

    def test_finds_ini_and_json(self, watcher, config_dir):
        ini = os.path.join(config_dir, "scenes", "test.ini")
        meta = os.path.join(config_dir, "metadata", "test.json")
        with open(ini, "w") as f:
            f.write("[test]\nimage=ubuntu:24.04\n")
        with open(meta, "w") as f:
            f.write('{"name": "test"}')
        files = watcher._scan_files()
        assert len(files) == 2
        assert ini in files
        assert meta in files

    def test_ignores_other_extensions(self, watcher, config_dir):
        txt = os.path.join(config_dir, "scenes", "notes.txt")
        with open(txt, "w") as f:
            f.write("not a config")
        files = watcher._scan_files()
        assert len(files) == 0


class TestExtractSceneName:
    def test_from_ini(self, watcher):
        assert watcher._extract_scene_name("/foo/scenes/my-scene.ini") == "my-scene"

    def test_from_json(self, watcher):
        assert watcher._extract_scene_name("/foo/metadata/my-scene.json") == "my-scene"


class TestPollOnce:
    def test_detects_new_file(self, watcher, config_dir, changes):
        # Initialize snapshot
        watcher._mtimes = watcher._scan_files()

        # Create a new file
        ini = os.path.join(config_dir, "scenes", "new-scene.ini")
        with open(ini, "w") as f:
            f.write("[new-scene]\nimage=ubuntu:24.04\n")

        watcher._poll_once()
        assert "new-scene" in changes

    def test_detects_modified_file(self, watcher, config_dir, changes):
        ini = os.path.join(config_dir, "scenes", "mod-scene.ini")
        with open(ini, "w") as f:
            f.write("[mod-scene]\nimage=ubuntu:24.04\n")

        # Initialize snapshot
        watcher._mtimes = watcher._scan_files()

        # Ensure mtime difference
        time.sleep(0.05)
        with open(ini, "w") as f:
            f.write("[mod-scene]\nimage=fedora:40\n")

        watcher._poll_once()
        assert "mod-scene" in changes

    def test_detects_deleted_file(self, watcher, config_dir, changes):
        ini = os.path.join(config_dir, "scenes", "del-scene.ini")
        with open(ini, "w") as f:
            f.write("[del-scene]\nimage=ubuntu:24.04\n")

        # Initialize snapshot
        watcher._mtimes = watcher._scan_files()

        os.remove(ini)
        watcher._poll_once()
        assert "del-scene" in changes

    def test_no_changes_no_callback(self, watcher, config_dir, changes):
        ini = os.path.join(config_dir, "scenes", "stable.ini")
        with open(ini, "w") as f:
            f.write("[stable]\nimage=ubuntu:24.04\n")

        watcher._mtimes = watcher._scan_files()
        watcher._poll_once()
        assert changes == []

    def test_callback_error_does_not_crash(self, config_dir):
        def bad_callback(name: str) -> None:
            raise RuntimeError("callback exploded")

        w = ConfigWatcher(config_dir=config_dir, callback=bad_callback, poll_interval=0.05)
        w._mtimes = w._scan_files()

        ini = os.path.join(config_dir, "scenes", "err.ini")
        with open(ini, "w") as f:
            f.write("[err]\n")
        # Should not raise
        w._poll_once()


class TestStartStop:
    def test_start_and_stop(self, watcher):
        watcher.start()
        assert watcher.is_running is True
        watcher.stop()
        assert watcher.is_running is False

    def test_double_start_noop(self, watcher):
        watcher.start()
        thread1 = watcher._thread
        watcher.start()
        assert watcher._thread is thread1
        watcher.stop()

    def test_stop_without_start_noop(self, watcher):
        watcher.stop()  # no error

    def test_detects_change_while_running(self, watcher, config_dir, changes):
        watcher.start()

        # Give the watcher time to take initial snapshot
        time.sleep(0.1)

        # Create a new file
        ini = os.path.join(config_dir, "scenes", "live-scene.ini")
        with open(ini, "w") as f:
            f.write("[live-scene]\nimage=ubuntu:24.04\n")

        # Wait for at least one poll cycle
        time.sleep(0.2)
        watcher.stop()

        assert "live-scene" in changes
