"""Top-level orchestrator with event bus for the Podium application."""

import contextlib
import threading
import time
from collections.abc import Callable
from enum import Enum

from core.config_watcher import ConfigWatcher
from core.container_engine import ContainerEngine, run_in_thread
from core.exceptions import (
    ContainerAlreadyRunning,
    ContainerAlreadyStopped,
    PodiumError,
)
from core.log_config import get_logger, setup_logging
from core.models import Play, Scene, SceneState
from core.play_manager import PlayManager
from core.scene_manager import SceneManager
from core.state_manager import StateManager

log = get_logger("podium_manager")


class EventType(Enum):
    """Events emitted by PodiumManager."""

    SCENE_STATE_CHANGED = "scene_state_changed"
    SCENE_CREATED = "scene_created"
    SCENE_DELETED = "scene_deleted"
    SCENE_UPDATED = "scene_updated"
    PLAY_CREATED = "play_created"
    PLAY_DELETED = "play_deleted"
    PLAY_UPDATED = "play_updated"
    PLAYS_CHANGED = "plays_changed"
    SCENES_CHANGED = "scenes_changed"
    ERROR_OCCURRED = "error_occurred"
    PREPARE_WORKSPACE = "prepare_workspace"
    PREREQUISITE_CHECK_FAILED = "prerequisite_check_failed"


class PodiumManager:
    """Main entry point for the Podium core library.

    Orchestrates all subsystems and provides a thread-safe event bus.
    """

    def __init__(
        self,
        config_dir: str | None = None,
        socket_path: str | None = None,
        debug: bool = False,
        quiet: bool = False,
    ) -> None:
        setup_logging(debug=debug, quiet=quiet)

        self._state_manager = StateManager(config_dir=config_dir)
        self._container_engine = ContainerEngine(socket_path=socket_path)
        self._play_manager = PlayManager(self._state_manager)
        self._scene_manager = SceneManager(self._state_manager, self._container_engine)

        self._config_watcher = ConfigWatcher(
            config_dir=self._state_manager.config_dir,
            callback=self._on_config_file_changed,
        )

        self._subscribers: dict[EventType, list[Callable]] = {}
        self._lock = threading.Lock()

        log.info("PodiumManager initialized")

    # --- Properties for subsystem access ---

    @property
    def scenes(self) -> SceneManager:
        return self._scene_manager

    @property
    def plays(self) -> PlayManager:
        return self._play_manager

    @property
    def engine(self) -> ContainerEngine:
        return self._container_engine

    @property
    def watcher(self) -> ConfigWatcher:
        return self._config_watcher

    # --- Event bus ---

    def subscribe(self, event: EventType, callback: Callable) -> None:
        """Subscribe to an event type."""
        with self._lock:
            if event not in self._subscribers:
                self._subscribers[event] = []
            self._subscribers[event].append(callback)

    def unsubscribe(self, event: EventType, callback: Callable) -> None:
        """Remove a subscription."""
        with self._lock:
            if event in self._subscribers:
                with contextlib.suppress(ValueError):
                    self._subscribers[event].remove(callback)

    def emit(self, event: EventType, **kwargs: object) -> None:
        """Emit an event to all subscribers. Thread-safe."""
        with self._lock:
            callbacks = list(self._subscribers.get(event, []))

        for cb in callbacks:
            try:
                cb(event, **kwargs)
            except Exception as e:
                log.error("Error in event handler for %s: %s", event.value, e)

    # --- Startup ---

    def startup(self) -> None:
        """Initialize the system: check prerequisites and load all data.

        Raises PodmanServiceUnavailable or DistroboxNotFound on failure.
        """
        log.info("Starting up Podium...")

        # Check Podman socket
        if not self._container_engine.check_podman_available():
            from core.exceptions import PodmanServiceUnavailable

            error = PodmanServiceUnavailable(
                "Podman socket is not available. "
                "Enable it with: systemctl --user enable --now podman.socket"
            )
            self.emit(EventType.PREREQUISITE_CHECK_FAILED, error=error)
            raise error

        # Check distrobox
        try:
            version = self._container_engine.check_distrobox_available()
            log.info("distrobox version: %s", version)
        except PodiumError as e:
            self.emit(EventType.PREREQUISITE_CHECK_FAILED, error=e)
            raise

        # Load scenes
        self._scene_manager.load_all_scenes()
        self.emit(EventType.SCENES_CHANGED)

        # Start file watcher
        self._config_watcher.start()
        log.info("Startup complete")

    def shutdown(self) -> None:
        """Shut down the system: stop watcher and clean up resources."""
        self._config_watcher.stop()
        log.info("Shutdown complete")

    def _on_config_file_changed(self, scene_name: str) -> None:
        """Handle a config file change detected by the watcher."""
        try:
            scene = self._scene_manager.get_scene_by_name(scene_name)
        except PodiumError:
            # Scene may have been deleted or not yet loaded
            log.debug("Changed file for unknown scene '%s', reloading all", scene_name)
            self._scene_manager.load_all_scenes()
            self.emit(EventType.SCENES_CHANGED)
            return

        # Reconcile and check for changes
        loaded = self._state_manager.read_scene(scene_name)
        changed = self._state_manager.reconcile_scene(loaded)
        if changed:
            self._state_manager.write_scene(loaded)
            # Update in-memory cache
            scene.applications = loaded.applications
            scene.additional_packages = loaded.additional_packages
            scene.image = loaded.image
            scene.init_hooks = loaded.init_hooks
            scene.volumes = loaded.volumes
            scene.environment_variables = loaded.environment_variables

            if scene.state == SceneState.RUNNING:
                with contextlib.suppress(Exception):
                    self._scene_manager.transition_state(scene.id, SceneState.UPDATING)
                self.emit(EventType.SCENE_STATE_CHANGED, scene=scene)

            self.emit(EventType.SCENE_UPDATED, scene=scene)
            log.info("Reconciled changes for scene '%s'", scene_name)

    # --- Scene workflows ---

    def launch_scene(self, scene_id: str) -> None:
        """Launch a scene: ensure container exists, start it, launch autolaunch apps.

        This is a blocking call. Use launch_scene_async for non-blocking.
        """
        scene = self._scene_manager.get_scene(scene_id)
        log.info("Launching scene '%s'...", scene.name)

        try:
            # Transition to STARTING
            self._scene_manager.transition_state(scene_id, SceneState.STARTING)
            self.emit(EventType.SCENE_STATE_CHANGED, scene=scene)

            # Ensure container exists (or rebuild if pending changes)
            ini_path = self._state_manager.get_scene_ini_path(scene.name)
            if scene.has_pending_changes and self._container_engine.container_exists(scene.name):
                log.info("Scene '%s' has pending changes, rebuilding container", scene.name)
                self._container_engine.replace_containers_from_config(ini_path)
            elif not self._container_engine.container_exists(scene.name):
                self._container_engine.create_containers_from_config(ini_path)

            # Start the container (ignore if already running)
            with contextlib.suppress(ContainerAlreadyRunning):
                self._container_engine.start_container(scene.name)

            # Signal the GNOME Shell extension to prepare the workspace
            self.emit(
                EventType.PREPARE_WORKSPACE,
                scene=scene,
                workspace_index=scene.workspace.pinned_workspace or -1,
            )

            # Launch autolaunch apps with a small delay between each
            autolaunch = self._scene_manager.get_autolaunch_apps(scene_id)
            for i, app in enumerate(autolaunch):
                try:
                    self._container_engine.export_application(scene.name, app.id)
                except PodiumError as e:
                    log.warning("Failed to export app '%s': %s", app.id, e)
                if i < len(autolaunch) - 1:
                    time.sleep(0.15)

            # Transition to RUNNING
            self._scene_manager.transition_state(scene_id, SceneState.RUNNING)
            scene.has_pending_changes = False
            self.emit(EventType.SCENE_STATE_CHANGED, scene=scene)
            log.info("Scene '%s' is now running", scene.name)

        except PodiumError as e:
            log.error("Failed to launch scene '%s': %s", scene.name, e)
            with contextlib.suppress(Exception):
                self._scene_manager.transition_state(
                    scene_id, SceneState.ERROR, error_message=str(e)
                )
            self.emit(EventType.SCENE_STATE_CHANGED, scene=scene)
            self.emit(EventType.ERROR_OCCURRED, error=e, scene=scene)
            raise

    def stop_scene(self, scene_id: str) -> None:
        """Stop a running scene. Blocking call."""
        scene = self._scene_manager.get_scene(scene_id)
        log.info("Stopping scene '%s'...", scene.name)

        try:
            self._scene_manager.transition_state(scene_id, SceneState.STOPPING)
            self.emit(EventType.SCENE_STATE_CHANGED, scene=scene)

            # Stop the container (ignore if already stopped)
            with contextlib.suppress(ContainerAlreadyStopped):
                self._container_engine.stop_container(scene.name)

            self._scene_manager.transition_state(scene_id, SceneState.STOPPED)
            self.emit(EventType.SCENE_STATE_CHANGED, scene=scene)
            log.info("Scene '%s' stopped", scene.name)

        except PodiumError as e:
            log.error("Failed to stop scene '%s': %s", scene.name, e)
            with contextlib.suppress(Exception):
                self._scene_manager.transition_state(
                    scene_id, SceneState.ERROR, error_message=str(e)
                )
            self.emit(EventType.SCENE_STATE_CHANGED, scene=scene)
            self.emit(EventType.ERROR_OCCURRED, error=e, scene=scene)
            raise

    def restart_scene(self, scene_id: str) -> None:
        """Restart a running scene: stop then launch. Blocking call."""
        self.stop_scene(scene_id)
        self.launch_scene(scene_id)

    def launch_scene_async(
        self, scene_id: str, callback: Callable | None = None
    ) -> threading.Thread:
        """Launch a scene on a background thread."""
        return run_in_thread(self.launch_scene, scene_id, callback=callback)

    def stop_scene_async(self, scene_id: str, callback: Callable | None = None) -> threading.Thread:
        """Stop a scene on a background thread."""
        return run_in_thread(self.stop_scene, scene_id, callback=callback)

    # --- Play convenience wrappers (with events) ---

    def create_play(self, name: str) -> Play:
        play = self._play_manager.create_play(name)
        self.emit(EventType.PLAY_CREATED, play=play)
        self.emit(EventType.PLAYS_CHANGED)
        return play

    def rename_play(self, old_name: str, new_name: str) -> Play:
        play = self._play_manager.rename_play(old_name, new_name)
        self.emit(EventType.PLAY_UPDATED, play=play)
        self.emit(EventType.PLAYS_CHANGED)
        return play

    def delete_play(self, name: str) -> None:
        self._play_manager.delete_play(name)
        self.emit(EventType.PLAY_DELETED, name=name)
        self.emit(EventType.PLAYS_CHANGED)

    def reorder_plays(self, ordered_names: list[str]) -> list[Play]:
        plays = self._play_manager.reorder_plays(ordered_names)
        self.emit(EventType.PLAYS_CHANGED)
        return plays

    # --- Scene convenience wrappers (with events) ---

    def create_scene(self, name: str, play_id: str = "", image: str = "ubuntu:24.04") -> Scene:
        scene = self._scene_manager.create_scene(name, play_id, image)
        self.emit(EventType.SCENE_CREATED, scene=scene)
        self.emit(EventType.SCENES_CHANGED)
        return scene

    def update_scene(self, scene: Scene) -> None:
        self._scene_manager.update_scene(scene)
        self.emit(EventType.SCENE_UPDATED, scene=scene)

    def delete_scene(self, scene_id: str, delete_container: bool = False) -> None:
        scene = self._scene_manager.get_scene(scene_id)
        if delete_container and self._container_engine.container_exists(scene.name):
            self._container_engine.delete_container(scene.name, force=True)
            log.info("Deleted container for scene '%s'", scene.name)
        name = self._scene_manager.delete_scene(scene_id)
        self.emit(EventType.SCENE_DELETED, name=name)
        self.emit(EventType.SCENES_CHANGED)

    def dismiss_error(self, scene_id: str) -> None:
        self._scene_manager.dismiss_error(scene_id)
        scene = self._scene_manager.get_scene(scene_id)
        self.emit(EventType.SCENE_STATE_CHANGED, scene=scene)

    def clone_scene(self, source_id: str, new_name: str) -> Scene:
        scene = self._scene_manager.clone_scene(source_id, new_name)
        self.emit(EventType.SCENE_CREATED, scene=scene)
        self.emit(EventType.SCENES_CHANGED)
        return scene

    def add_application(
        self,
        scene_id: str,
        app_id: str,
        source: str = "apt",
        autolaunch: bool = True,
        install_now: bool = False,
    ) -> None:
        """Add an application to a scene, optionally installing on-the-fly."""
        from core.models import AppSource

        app_source = AppSource(source)
        self._scene_manager.add_application(
            scene_id, app_id, source=app_source, autolaunch=autolaunch, install_now=install_now
        )
        self.emit(EventType.SCENE_UPDATED, scene=self._scene_manager.get_scene(scene_id))

    def remove_application(self, scene_id: str, app_id: str, uninstall_now: bool = False) -> None:
        """Remove an application from a scene, optionally uninstalling on-the-fly."""
        self._scene_manager.remove_application(scene_id, app_id, uninstall_now=uninstall_now)
        self.emit(EventType.SCENE_UPDATED, scene=self._scene_manager.get_scene(scene_id))

    def export_scene(self, scene_id: str, output_path: str) -> str:
        """Export a scene to a portable YAML file. Returns the output path."""
        return self._scene_manager.export_scene(scene_id, output_path, version="0.1.0")

    def import_scene(self, yaml_path: str, play_id: str = "", conflict: str = "cancel") -> Scene:
        """Import a scene from a portable YAML file."""
        scene = self._scene_manager.import_scene(yaml_path, play_id, conflict)
        self.emit(EventType.SCENE_CREATED, scene=scene)
        self.emit(EventType.SCENES_CHANGED)
        return scene
