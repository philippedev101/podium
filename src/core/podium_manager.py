"""Top-level orchestrator with event bus for the Podium application."""

import threading
from enum import Enum
from typing import Callable, Optional

from core.container_engine import ContainerEngine, run_in_thread
from core.exceptions import (
    ContainerAlreadyRunning,
    ContainerAlreadyStopped,
    PodiumError,
)
from core.log_config import get_logger, setup_logging
from core.models import AppSource, Play, Scene, SceneState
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
    PREREQUISITE_CHECK_FAILED = "prerequisite_check_failed"


class PodiumManager:
    """Main entry point for the Podium core library.

    Orchestrates all subsystems and provides a thread-safe event bus.
    """

    def __init__(
        self,
        config_dir: Optional[str] = None,
        socket_path: Optional[str] = None,
        debug: bool = False,
    ) -> None:
        setup_logging(debug=debug)

        self._state_manager = StateManager(config_dir=config_dir)
        self._container_engine = ContainerEngine(socket_path=socket_path)
        self._play_manager = PlayManager(self._state_manager)
        self._scene_manager = SceneManager(self._state_manager, self._container_engine)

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
                try:
                    self._subscribers[event].remove(callback)
                except ValueError:
                    pass

    def emit(self, event: EventType, **kwargs) -> None:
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
        log.info("Startup complete")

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

            # Ensure container exists
            if not self._container_engine.container_exists(scene.name):
                ini_path = self._state_manager.get_scene_ini_path(scene.name)
                self._container_engine.create_containers_from_config(ini_path)

            # Start the container
            try:
                self._container_engine.start_container(scene.name)
            except ContainerAlreadyRunning:
                pass  # already running, that's fine

            # Launch autolaunch apps
            autolaunch = self._scene_manager.get_autolaunch_apps(scene_id)
            for app in autolaunch:
                try:
                    self._container_engine.export_application(scene.name, app.id)
                except PodiumError as e:
                    log.warning("Failed to export app '%s': %s", app.id, e)

            # Transition to RUNNING
            self._scene_manager.transition_state(scene_id, SceneState.RUNNING)
            scene.has_pending_changes = False
            self.emit(EventType.SCENE_STATE_CHANGED, scene=scene)
            log.info("Scene '%s' is now running", scene.name)

        except PodiumError as e:
            log.error("Failed to launch scene '%s': %s", scene.name, e)
            try:
                self._scene_manager.transition_state(
                    scene_id, SceneState.ERROR, error_message=str(e)
                )
            except Exception:
                pass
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

            try:
                self._container_engine.stop_container(scene.name)
            except ContainerAlreadyStopped:
                pass  # already stopped, that's fine

            self._scene_manager.transition_state(scene_id, SceneState.STOPPED)
            self.emit(EventType.SCENE_STATE_CHANGED, scene=scene)
            log.info("Scene '%s' stopped", scene.name)

        except PodiumError as e:
            log.error("Failed to stop scene '%s': %s", scene.name, e)
            try:
                self._scene_manager.transition_state(
                    scene_id, SceneState.ERROR, error_message=str(e)
                )
            except Exception:
                pass
            self.emit(EventType.SCENE_STATE_CHANGED, scene=scene)
            self.emit(EventType.ERROR_OCCURRED, error=e, scene=scene)
            raise

    def launch_scene_async(
        self, scene_id: str, callback: Optional[Callable] = None
    ) -> threading.Thread:
        """Launch a scene on a background thread."""
        return run_in_thread(self.launch_scene, scene_id, callback=callback)

    def stop_scene_async(
        self, scene_id: str, callback: Optional[Callable] = None
    ) -> threading.Thread:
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

    def create_scene(
        self, name: str, play_id: str = "", image: str = "ubuntu:24.04"
    ) -> Scene:
        scene = self._scene_manager.create_scene(name, play_id, image)
        self.emit(EventType.SCENE_CREATED, scene=scene)
        self.emit(EventType.SCENES_CHANGED)
        return scene

    def update_scene(self, scene: Scene) -> None:
        self._scene_manager.update_scene(scene)
        self.emit(EventType.SCENE_UPDATED, scene=scene)

    def delete_scene(self, scene_id: str) -> None:
        name = self._scene_manager.delete_scene(scene_id)
        self.emit(EventType.SCENE_DELETED, name=name)
        self.emit(EventType.SCENES_CHANGED)

    def clone_scene(self, source_id: str, new_name: str) -> Scene:
        scene = self._scene_manager.clone_scene(source_id, new_name)
        self.emit(EventType.SCENE_CREATED, scene=scene)
        self.emit(EventType.SCENES_CHANGED)
        return scene

    def export_scene(self, scene_id: str, output_path: str) -> str:
        """Export a scene to a portable YAML file. Returns the output path."""
        return self._scene_manager.export_scene(
            scene_id, output_path, version="0.1.0"
        )

    def import_scene(
        self, yaml_path: str, play_id: str = "", conflict: str = "cancel"
    ) -> Scene:
        """Import a scene from a portable YAML file."""
        scene = self._scene_manager.import_scene(yaml_path, play_id, conflict)
        self.emit(EventType.SCENE_CREATED, scene=scene)
        self.emit(EventType.SCENES_CHANGED)
        return scene
