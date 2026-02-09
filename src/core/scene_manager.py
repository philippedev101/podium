"""Scene CRUD, state machine, in-memory cache, and app management."""

from pathlib import Path

import yaml

from core.container_engine import ContainerEngine
from core.exceptions import (
    ConfigurationFileError,
    DuplicateName,
    InvalidStateTransition,
    SceneNotFound,
)
from core.log_config import get_logger
from core.models import Application, AppSource, Scene, SceneState, WorkspaceConfig
from core.state_manager import StateManager

log = get_logger("scene_manager")

# Valid state transitions: current_state -> set of allowed next states
_VALID_TRANSITIONS: dict[SceneState, set[SceneState]] = {
    SceneState.STOPPED: {SceneState.STARTING, SceneState.UPDATING, SceneState.ERROR},
    SceneState.STARTING: {SceneState.RUNNING, SceneState.ERROR},
    SceneState.RUNNING: {SceneState.STOPPING, SceneState.UPDATING, SceneState.ERROR},
    SceneState.STOPPING: {SceneState.STOPPED, SceneState.ERROR},
    SceneState.UPDATING: {SceneState.STOPPED, SceneState.STARTING, SceneState.ERROR},
    SceneState.ERROR: {SceneState.STOPPED, SceneState.STARTING},
}


class SceneManager:
    """Manages Scene lifecycle, state machine, and application configuration."""

    def __init__(self, state_manager: StateManager, container_engine: ContainerEngine) -> None:
        self._state = state_manager
        self._engine = container_engine
        self._scenes: dict[str, Scene] = {}  # id -> Scene

    def load_all_scenes(self) -> None:
        """Discover, load, reconcile, and sync runtime state for all scenes."""
        self._scenes.clear()
        scene_names = self._state.discover_scenes()

        for name in scene_names:
            try:
                scene = self._state.read_scene(name)
                changed = self._state.reconcile_scene(scene)
                if changed:
                    self._state.write_scene(scene)
                self._sync_runtime_state(scene)
                self._scenes[scene.id] = scene
                log.debug("Loaded scene '%s' (state=%s)", scene.name, scene.state.value)
            except Exception as e:
                log.error("Failed to load scene '%s': %s", name, e)

        log.info("Loaded %d scenes", len(self._scenes))

    def _sync_runtime_state(self, scene: Scene) -> None:
        """Derive scene state from Podman container status."""
        try:
            if self._engine.container_exists(scene.name):
                info = self._engine.get_container_status(scene.name)
                if info.status == "running":
                    scene.state = SceneState.RUNNING
                else:
                    scene.state = SceneState.STOPPED
            else:
                scene.state = SceneState.STOPPED
        except Exception as e:
            log.warning("Could not sync runtime state for '%s': %s", scene.name, e)
            scene.state = SceneState.STOPPED

    # --- CRUD ---

    def get_scene(self, scene_id: str) -> Scene:
        """Get a scene by ID."""
        scene = self._scenes.get(scene_id)
        if scene is None:
            raise SceneNotFound(f"Scene with id '{scene_id}' not found")
        return scene

    def get_scene_by_name(self, name: str) -> Scene:
        """Get a scene by name."""
        for scene in self._scenes.values():
            if scene.name == name:
                return scene
        raise SceneNotFound(f"Scene '{name}' not found")

    def list_scenes(self, play_id: str | None = None) -> list[Scene]:
        """List all scenes, optionally filtered by play_id."""
        scenes = list(self._scenes.values())
        if play_id is not None:
            scenes = [s for s in scenes if s.play_id == play_id]
        return scenes

    def create_scene(self, name: str, play_id: str = "", image: str = "ubuntu:24.04") -> Scene:
        """Create a new scene. Raises DuplicateName if name is taken."""
        for s in self._scenes.values():
            if s.name == name:
                raise DuplicateName(f"Scene '{name}' already exists")

        scene = Scene(name=name, play_id=play_id, image=image)
        self._state.write_scene(scene)
        self._scenes[scene.id] = scene
        log.info("Created scene '%s' (id=%s)", name, scene.id)
        return scene

    def update_scene(self, scene: Scene) -> None:
        """Persist updates to a scene."""
        self._state.write_scene(scene)
        self._scenes[scene.id] = scene
        log.debug("Updated scene '%s'", scene.name)

    def delete_scene(self, scene_id: str) -> str:
        """Delete a scene by ID. Returns the deleted scene's name."""
        scene = self.get_scene(scene_id)
        name = scene.name
        self._state.delete_scene(name)
        del self._scenes[scene_id]
        log.info("Deleted scene '%s'", name)
        return name

    def clone_scene(self, source_id: str, new_name: str) -> Scene:
        """Clone a scene's configuration under a new name."""
        source = self.get_scene(source_id)
        for s in self._scenes.values():
            if s.name == new_name:
                raise DuplicateName(f"Scene '{new_name}' already exists")

        clone = Scene(
            name=new_name,
            play_id=source.play_id,
            icon=source.icon,
            applications=[
                Application(id=a.id, source=a.source, autolaunch=a.autolaunch)
                for a in source.applications
            ],
            environment_variables=dict(source.environment_variables),
            workspace=source.workspace,
            image=source.image,
            additional_packages=list(source.additional_packages),
            init_hooks=list(source.init_hooks),
            volumes=list(source.volumes),
        )
        self._state.write_scene(clone)
        self._scenes[clone.id] = clone
        log.info("Cloned scene '%s' -> '%s'", source.name, new_name)
        return clone

    # --- State machine ---

    def transition_state(
        self, scene_id: str, new_state: SceneState, error_message: str | None = None
    ) -> None:
        """Transition a scene to a new state, enforcing valid transitions."""
        scene = self.get_scene(scene_id)
        allowed = _VALID_TRANSITIONS.get(scene.state, set())

        if new_state not in allowed:
            raise InvalidStateTransition(
                f"Cannot transition '{scene.name}' from {scene.state.value} to {new_state.value}"
            )

        old_state = scene.state
        scene.state = new_state
        scene.error_message = error_message if new_state == SceneState.ERROR else None

        log.info("Scene '%s' state: %s -> %s", scene.name, old_state.value, new_state.value)

    def dismiss_error(self, scene_id: str) -> None:
        """Reset a scene from ERROR state back to STOPPED."""
        scene = self.get_scene(scene_id)
        if scene.state != SceneState.ERROR:
            return
        scene.state = SceneState.STOPPED
        scene.error_message = None
        log.info("Dismissed error for scene '%s'", scene.name)

    # --- Application management ---

    def add_application(
        self,
        scene_id: str,
        app_id: str,
        source: AppSource = AppSource.APT,
        autolaunch: bool = True,
        install_now: bool = False,
    ) -> None:
        """Add an application to a scene.

        If install_now is True and the scene is RUNNING, install the package
        inside the container on-the-fly. On failure, reverts config changes.
        """
        scene = self.get_scene(scene_id)
        for app in scene.applications:
            if app.id == app_id:
                return  # already exists

        app = Application(id=app_id, source=source, autolaunch=autolaunch)
        scene.applications.append(app)

        # Sync APT apps to additional_packages
        if source == AppSource.APT and app_id not in scene.additional_packages:
            scene.additional_packages.append(app_id)

        scene.has_pending_changes = True
        self._state.write_scene(scene)
        log.info("Added app '%s' to scene '%s'", app_id, scene.name)

        # On-the-fly installation in running container
        if install_now and scene.state == SceneState.RUNNING:
            try:
                self._engine.install_package(scene.name, app_id, source=source.value)
                self._engine.export_application(scene.name, app_id)
                log.info("Installed app '%s' on-the-fly in '%s'", app_id, scene.name)
            except Exception as e:
                # Revert config changes on failure
                log.error("On-the-fly install of '%s' failed, reverting: %s", app_id, e)
                scene.applications = [a for a in scene.applications if a.id != app_id]
                if app_id in scene.additional_packages:
                    scene.additional_packages.remove(app_id)
                self._state.write_scene(scene)
                raise

    def remove_application(self, scene_id: str, app_id: str, uninstall_now: bool = False) -> None:
        """Remove an application from a scene.

        If uninstall_now is True and the scene is RUNNING, remove the package
        from the running container and unexport the launcher.
        """
        scene = self.get_scene(scene_id)
        original_len = len(scene.applications)

        # Find the app's source before removing
        removed_source = AppSource.APT
        for app in scene.applications:
            if app.id == app_id:
                removed_source = app.source
                break

        scene.applications = [a for a in scene.applications if a.id != app_id]

        if len(scene.applications) == original_len:
            return  # not found, nothing to do

        # Remove from additional_packages if APT
        if app_id in scene.additional_packages:
            scene.additional_packages.remove(app_id)

        scene.has_pending_changes = True
        self._state.write_scene(scene)
        log.info("Removed app '%s' from scene '%s'", app_id, scene.name)

        # On-the-fly removal in running container
        if uninstall_now and scene.state == SceneState.RUNNING:
            try:
                self._engine.unexport_application(scene.name, app_id)
                self._engine.remove_package(scene.name, app_id, source=removed_source.value)
                log.info("Uninstalled app '%s' on-the-fly from '%s'", app_id, scene.name)
            except Exception as e:
                log.warning("On-the-fly removal of '%s' failed: %s", app_id, e)

    def toggle_autolaunch(self, scene_id: str, app_id: str) -> bool:
        """Toggle autolaunch for an app. Returns the new autolaunch value."""
        scene = self.get_scene(scene_id)
        for app in scene.applications:
            if app.id == app_id:
                app.autolaunch = not app.autolaunch
                self._state.write_scene(scene)
                log.debug(
                    "Toggled autolaunch for '%s' in '%s': %s",
                    app_id,
                    scene.name,
                    app.autolaunch,
                )
                return app.autolaunch
        raise SceneNotFound(f"App '{app_id}' not found in scene")

    def get_autolaunch_apps(self, scene_id: str) -> list[Application]:
        """Return all applications with autolaunch=True for a scene."""
        scene = self.get_scene(scene_id)
        return [a for a in scene.applications if a.autolaunch]

    # --- Import / Export ---

    def export_scene(self, scene_id: str, output_path: str, version: str = "0.1.0") -> str:
        """Export a scene to a portable YAML file.

        Returns the absolute path of the written file.
        """
        scene = self.get_scene(scene_id)

        # Build metadata, stripping installation-specific fields
        meta = scene.to_metadata_dict()
        for key in ("id", "format_version", "play_id"):
            meta.pop(key, None)

        # Build container definition
        container = scene.to_ini_dict()

        document = {
            "podium_export_version": "1.0",
            "exported_by": f"Podium v{version}",
            "scene_metadata": meta,
            "container_definition": container,
        }

        out = Path(output_path)
        out.write_text(yaml.dump(document, default_flow_style=False, sort_keys=False))
        log.info("Exported scene '%s' to %s", scene.name, out)
        return str(out.resolve())

    def import_scene(
        self,
        yaml_path: str,
        play_id: str = "",
        conflict: str = "cancel",
    ) -> Scene:
        """Import a scene from a portable YAML file.

        Args:
            yaml_path: Path to the .podium.yml file.
            play_id: Play to assign the imported scene to.
            conflict: How to handle name collisions — "cancel", "overwrite", or "rename".

        Returns the created Scene.
        """
        path = Path(yaml_path)
        try:
            raw = path.read_text()
            doc = yaml.safe_load(raw)
        except (OSError, yaml.YAMLError) as e:
            raise ConfigurationFileError(f"Cannot read export file: {e}") from e

        if not isinstance(doc, dict) or "podium_export_version" not in doc:
            raise ConfigurationFileError("Invalid export file: missing podium_export_version")

        if doc["podium_export_version"] != "1.0":
            raise ConfigurationFileError(
                f"Unsupported export version: {doc['podium_export_version']}"
            )

        meta = doc.get("scene_metadata")
        container = doc.get("container_definition")
        if not isinstance(meta, dict) or not isinstance(container, dict):
            raise ConfigurationFileError(
                "Invalid export file: missing scene_metadata or container_definition"
            )

        name = meta.get("name", "")
        if not name:
            raise ConfigurationFileError("Invalid export file: scene name is empty")

        # Conflict handling
        existing = None
        for s in self._scenes.values():
            if s.name == name:
                existing = s
                break

        if existing is not None:
            if conflict == "cancel":
                raise DuplicateName(f"Scene '{name}' already exists")
            elif conflict == "overwrite":
                self._state.delete_scene(existing.name)
                del self._scenes[existing.id]
                log.info("Overwriting existing scene '%s'", name)
            elif conflict == "rename":
                suffix = 1
                while any(s.name == f"{name} ({suffix})" for s in self._scenes.values()):
                    suffix += 1
                name = f"{name} ({suffix})"
                log.info("Renamed imported scene to '%s'", name)

        # Build Scene from the imported data
        apps = [Application.from_dict(a) for a in meta.get("applications", [])]
        workspace = WorkspaceConfig.from_dict(meta.get("workspace", {}))

        # Parse container definition
        image = container.get("image", "ubuntu:24.04")
        additional_packages = container.get("additional_packages", "")
        if isinstance(additional_packages, str):
            additional_packages = additional_packages.split() if additional_packages else []
        init_hooks = container.get("init_hooks", "")
        if isinstance(init_hooks, str):
            init_hooks = init_hooks.split("\n") if init_hooks else []
        volumes = container.get("volumes", "")
        if isinstance(volumes, str):
            volumes = volumes.split("\n") if volumes else []

        scene = Scene(
            name=name,
            play_id=play_id,
            icon=meta.get("icon", "application-x-executable"),
            applications=apps,
            environment_variables=dict(meta.get("environment_variables", {})),
            workspace=workspace,
            image=image,
            additional_packages=additional_packages,
            init_hooks=init_hooks,
            volumes=volumes,
        )

        self._state.write_scene(scene)
        self._scenes[scene.id] = scene
        log.info("Imported scene '%s' (id=%s)", scene.name, scene.id)
        return scene
