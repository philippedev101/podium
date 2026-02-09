"""Data migration framework for Podium metadata files."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from core.exceptions import ConfigurationFileError
from core.log_config import get_logger

log = get_logger("migration")

CURRENT_FORMAT_VERSION = "1.0"


@dataclass
class Migration:
    """A single migration step between format versions."""

    from_version: str
    to_version: str
    migrate: Callable[[dict], dict]
    description: str = ""


_MIGRATIONS: list[Migration] = []


def register_migration(
    from_v: str, to_v: str, description: str = ""
) -> Callable[[Callable[[dict], dict]], Callable[[dict], dict]]:
    """Decorator to register a migration function."""

    def decorator(func: Callable[[dict], dict]) -> Callable[[dict], dict]:
        _MIGRATIONS.append(Migration(from_v, to_v, func, description))
        return func

    return decorator


def get_migration_chain(from_version: str, to_version: str) -> list[Migration]:
    """Return ordered migrations from from_version to to_version.

    Raises ConfigurationFileError if no path exists.
    """
    if from_version == to_version:
        return []

    # Build adjacency map
    by_from: dict[str, Migration] = {}
    for m in _MIGRATIONS:
        by_from[m.from_version] = m

    chain: list[Migration] = []
    current = from_version
    visited: set[str] = set()

    while current != to_version:
        if current in visited:
            raise ConfigurationFileError(f"Circular migration detected at version '{current}'")
        visited.add(current)

        migration = by_from.get(current)
        if migration is None:
            raise ConfigurationFileError(
                f"No migration path from '{from_version}' to '{to_version}' (stuck at '{current}')"
            )
        chain.append(migration)
        current = migration.to_version

    return chain


def migrate_metadata(data: dict, target_version: str = CURRENT_FORMAT_VERSION) -> dict:
    """Apply all needed migrations. Returns migrated data (may be same object if no-op)."""
    current_version = data.get("format_version", "1.0")
    if current_version == target_version:
        return data

    chain = get_migration_chain(current_version, target_version)

    for migration in chain:
        log.info(
            "Migrating from %s to %s: %s",
            migration.from_version,
            migration.to_version,
            migration.description or "(no description)",
        )
        data = migration.migrate(data)
        data["format_version"] = migration.to_version

    return data
