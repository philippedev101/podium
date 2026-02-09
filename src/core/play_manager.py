"""Play CRUD operations — thin wrapper over StateManager."""

from core.exceptions import DuplicateName, PlayNotFound
from core.log_config import get_logger
from core.models import Play
from core.state_manager import StateManager

log = get_logger("play_manager")


class PlayManager:
    """Manages Play lifecycle operations."""

    def __init__(self, state_manager: StateManager) -> None:
        self._state = state_manager

    def list_plays(self) -> list[Play]:
        """Return all plays sorted by order."""
        return self._state.list_plays()

    def get_play(self, name: str) -> Play:
        """Get a single play by name."""
        return self._state.read_play(name)

    def create_play(self, name: str) -> Play:
        """Create a new play. Raises DuplicateName if name is taken."""
        existing = self._state.list_plays()
        for p in existing:
            if p.name == name:
                raise DuplicateName(f"Play '{name}' already exists")

        max_order = max((p.order for p in existing), default=-1)
        play = Play(name=name, order=max_order + 1)
        self._state.write_play(play)
        log.info("Created play '%s' (id=%s)", name, play.id)
        return play

    def rename_play(self, old_name: str, new_name: str) -> Play:
        """Rename a play. Raises PlayNotFound or DuplicateName."""
        if old_name == new_name:
            return self._state.read_play(old_name)

        # Check new name not taken
        existing = self._state.list_plays()
        for p in existing:
            if p.name == new_name:
                raise DuplicateName(f"Play '{new_name}' already exists")

        play = self._state.read_play(old_name)
        self._state.delete_play(old_name)
        play.name = new_name
        self._state.write_play(play)
        log.info("Renamed play '%s' -> '%s'", old_name, new_name)
        return play

    def delete_play(self, name: str) -> None:
        """Delete a play by name."""
        self._state.delete_play(name)
        log.info("Deleted play '%s'", name)

    def reorder_plays(self, ordered_names: list[str]) -> list[Play]:
        """Reorder plays according to the given name list."""
        plays_by_name = {p.name: p for p in self._state.list_plays()}

        for i, name in enumerate(ordered_names):
            if name not in plays_by_name:
                raise PlayNotFound(f"Play '{name}' not found")
            play = plays_by_name[name]
            play.order = i
            self._state.write_play(play)

        log.info("Reordered plays: %s", ordered_names)
        return self._state.list_plays()
