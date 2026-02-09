"""File I/O layer for Podium configuration (INI, JSON, atomic writes)."""

import configparser
import contextlib
import json
import os
import re
import shutil
import tempfile

from core.exceptions import ConfigurationFileError, PlayNotFound, SceneNotFound
from core.log_config import get_logger
from core.migration import CURRENT_FORMAT_VERSION, migrate_metadata
from core.models import Application, AppSource, Play, Scene

log = get_logger("state_manager")

_SAFE_FILENAME_RE = re.compile(r"[^\w\s\-]")


def _safe_filename(name: str) -> str:
    """Normalize a name for filesystem use."""
    name = _SAFE_FILENAME_RE.sub("", name)
    name = name.strip().replace(" ", "_")
    return name or "unnamed"


class StateManager:
    """Exclusive interface for all Podium filesystem operations."""

    def __init__(self, config_dir: str | None = None) -> None:
        self._config_dir = config_dir or os.path.join(os.path.expanduser("~"), ".config", "podium")
        self._scenes_dir = os.path.join(self._config_dir, "scenes")
        self._metadata_dir = os.path.join(self._config_dir, "metadata")
        self._plays_dir = os.path.join(self._config_dir, "plays")
        self._ensure_dirs()

    @property
    def config_dir(self) -> str:
        return self._config_dir

    def _ensure_dirs(self) -> None:
        for d in (self._scenes_dir, self._metadata_dir, self._plays_dir):
            os.makedirs(d, exist_ok=True)

    # --- Atomic write helpers ---

    def _atomic_write(self, path: str, content: str) -> None:
        """Write content to a file atomically via tempfile + os.replace."""
        dir_name = os.path.dirname(path)
        fd, tmp_path = tempfile.mkstemp(dir=dir_name, suffix=".tmp")
        try:
            with os.fdopen(fd, "w") as f:
                f.write(content)
            os.replace(tmp_path, path)
        except BaseException:
            with contextlib.suppress(OSError):
                os.unlink(tmp_path)
            raise

    def _write_json(self, path: str, data: dict) -> None:
        self._atomic_write(path, json.dumps(data, indent=2) + "\n")

    def _read_json(self, path: str) -> dict:
        try:
            with open(path) as f:
                return json.load(f)
        except (OSError, json.JSONDecodeError) as e:
            raise ConfigurationFileError(f"Cannot read {path}: {e}") from e

    # --- Play I/O ---

    def _play_path(self, name: str) -> str:
        return os.path.join(self._plays_dir, f"{_safe_filename(name)}.json")

    def list_plays(self) -> list[Play]:
        plays = []
        for filename in sorted(os.listdir(self._plays_dir)):
            if not filename.endswith(".json"):
                continue
            path = os.path.join(self._plays_dir, filename)
            try:
                data = self._read_json(path)
                plays.append(Play.from_dict(data))
            except ConfigurationFileError:
                log.warning("Skipping unreadable play file: %s", filename)
        plays.sort(key=lambda p: p.order)
        return plays

    def read_play(self, name: str) -> Play:
        path = self._play_path(name)
        if not os.path.exists(path):
            raise PlayNotFound(f"Play '{name}' not found")
        return Play.from_dict(self._read_json(path))

    def write_play(self, play: Play) -> None:
        path = self._play_path(play.name)
        self._write_json(path, play.to_dict())
        log.debug("Wrote play '%s' to %s", play.name, path)

    def delete_play(self, name: str) -> None:
        path = self._play_path(name)
        if not os.path.exists(path):
            raise PlayNotFound(f"Play '{name}' not found")
        os.remove(path)
        log.info("Deleted play file: %s", path)

    # --- Scene I/O ---

    def _scene_ini_path(self, name: str) -> str:
        return os.path.join(self._scenes_dir, f"{_safe_filename(name)}.ini")

    def _scene_metadata_path(self, name: str) -> str:
        return os.path.join(self._metadata_dir, f"{_safe_filename(name)}.json")

    def get_scene_ini_path(self, name: str) -> str:
        """Return the INI file path for a scene (for distrobox-assemble)."""
        return self._scene_ini_path(name)

    def discover_scenes(self) -> list[str]:
        """Return names of scenes found on disk (by metadata files)."""
        names = []
        for filename in sorted(os.listdir(self._metadata_dir)):
            if filename.endswith(".json"):
                names.append(filename[:-5])  # strip .json
        return names

    def read_scene(self, name: str) -> Scene:
        """Load a scene from both its .ini and .json files."""
        meta_path = self._scene_metadata_path(name)
        ini_path = self._scene_ini_path(name)

        if not os.path.exists(meta_path):
            raise SceneNotFound(f"Scene '{name}' metadata not found")

        # Load metadata
        data = self._read_json(meta_path)

        # Migrate if format version is outdated
        file_version = data.get("format_version", "1.0")
        if file_version != CURRENT_FORMAT_VERSION:
            backup_path = meta_path + ".bak"
            try:
                shutil.copy2(meta_path, backup_path)
                data = migrate_metadata(data)
                self._write_json(meta_path, data)
                os.remove(backup_path)
                log.info(
                    "Migrated scene '%s' from v%s to v%s",
                    name,
                    file_version,
                    CURRENT_FORMAT_VERSION,
                )
            except Exception:
                # Restore from backup on failure
                if os.path.exists(backup_path):
                    shutil.copy2(backup_path, meta_path)
                    os.remove(backup_path)
                raise

        scene = Scene.from_metadata_dict(data)

        # Load INI if present
        if os.path.exists(ini_path):
            self._load_ini_into_scene(scene, ini_path)
        else:
            log.warning("INI file missing for scene '%s'", name)

        return scene

    def _load_ini_into_scene(self, scene: Scene, ini_path: str) -> None:
        """Read distrobox.ini and apply container definition fields to scene."""
        config = configparser.ConfigParser()
        try:
            config.read(ini_path)
        except configparser.Error as e:
            raise ConfigurationFileError(f"Cannot parse {ini_path}: {e}") from e

        # The section name is the scene name
        section = scene.name
        if not config.has_section(section):
            # Try first section as fallback
            sections = config.sections()
            if sections:
                section = sections[0]
            else:
                return

        if config.has_option(section, "image"):
            scene.image = config.get(section, "image")
        if config.has_option(section, "additional_packages"):
            raw = config.get(section, "additional_packages")
            scene.additional_packages = raw.split()
        if config.has_option(section, "init_hooks"):
            raw = config.get(section, "init_hooks")
            scene.init_hooks = [line.strip() for line in raw.splitlines() if line.strip()]
        if config.has_option(section, "volumes"):
            raw = config.get(section, "volumes")
            scene.volumes = [line.strip() for line in raw.splitlines() if line.strip()]

    def write_scene(self, scene: Scene) -> None:
        """Write both the metadata.json and distrobox.ini for a scene."""
        # Write metadata
        meta_path = self._scene_metadata_path(scene.name)
        self._write_json(meta_path, scene.to_metadata_dict())

        # Write INI
        ini_path = self._scene_ini_path(scene.name)
        config = configparser.ConfigParser()
        config[scene.name] = scene.to_ini_dict()

        ini_content = self._config_to_string(config)
        self._atomic_write(ini_path, ini_content)

        log.debug("Wrote scene '%s' to disk", scene.name)

    def _config_to_string(self, config: configparser.ConfigParser) -> str:
        """Serialize a ConfigParser to string without the DEFAULT section header."""
        import io

        buf = io.StringIO()
        config.write(buf)
        return buf.getvalue()

    def delete_scene(self, name: str) -> None:
        """Remove both .ini and .json files for a scene."""
        meta_path = self._scene_metadata_path(name)
        ini_path = self._scene_ini_path(name)

        if not os.path.exists(meta_path) and not os.path.exists(ini_path):
            raise SceneNotFound(f"Scene '{name}' not found on disk")

        for path in (meta_path, ini_path):
            if os.path.exists(path):
                os.remove(path)

        log.info("Deleted scene files for '%s'", name)

    # --- Reconciliation (spec 16) ---

    def reconcile_scene(self, scene: Scene) -> bool:
        """Sync APT packages between INI and metadata. Returns True if changed."""
        ini_apps = set(scene.additional_packages)
        meta_apps = {app.id for app in scene.applications if app.source == AppSource.APT}

        changed = False

        # Apps added manually to .ini but not in metadata
        added_to_ini = ini_apps - meta_apps
        for app_id in added_to_ini:
            scene.applications.append(Application(id=app_id, source=AppSource.APT, autolaunch=True))
            log.info("Reconciliation: added '%s' from INI to metadata", app_id)
            changed = True

        # Apps removed from .ini but still in metadata
        removed_from_ini = meta_apps - ini_apps
        if removed_from_ini:
            scene.applications = [
                app
                for app in scene.applications
                if not (app.source == AppSource.APT and app.id in removed_from_ini)
            ]
            for app_id in removed_from_ini:
                log.info(
                    "Reconciliation: removed '%s' from metadata (missing in INI)",
                    app_id,
                )
            changed = True

        return changed
