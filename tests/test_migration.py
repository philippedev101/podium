"""Tests for core.migration — format version migration framework."""

import json
import os

import pytest

from core.exceptions import ConfigurationFileError
from core.migration import (
    _MIGRATIONS,
    CURRENT_FORMAT_VERSION,
    Migration,
    get_migration_chain,
    migrate_metadata,
    register_migration,
)


@pytest.fixture(autouse=True)
def clean_migrations():
    """Save and restore the global migration registry around each test."""
    original = list(_MIGRATIONS)
    _MIGRATIONS.clear()
    yield
    _MIGRATIONS.clear()
    _MIGRATIONS.extend(original)


def _register(from_v: str, to_v: str, transform=None, description: str = ""):
    """Helper to register a test migration."""
    if transform is None:
        transform = lambda data: data  # noqa: E731
    _MIGRATIONS.append(Migration(from_v, to_v, transform, description))


class TestMigrateMetadata:
    def test_no_migration_needed(self):
        data = {"format_version": CURRENT_FORMAT_VERSION, "name": "test"}
        result = migrate_metadata(data)
        assert result is data  # same object, no-op

    def test_single_migration(self):
        def add_field(data):
            data["new_field"] = "added"
            return data

        _register("0.9", "1.0", add_field, "Add new_field")

        data = {"format_version": "0.9", "name": "test"}
        result = migrate_metadata(data, target_version="1.0")
        assert result["new_field"] == "added"
        assert result["format_version"] == "1.0"

    def test_chain_migration(self):
        def step1(data):
            data["step1"] = True
            return data

        def step2(data):
            data["step2"] = True
            return data

        _register("1.0", "1.1", step1, "Step 1")
        _register("1.1", "1.2", step2, "Step 2")

        data = {"format_version": "1.0", "name": "test"}
        result = migrate_metadata(data, target_version="1.2")
        assert result["step1"] is True
        assert result["step2"] is True
        assert result["format_version"] == "1.2"

    def test_migration_idempotent(self):
        data = {"format_version": "1.0", "name": "test"}
        result = migrate_metadata(data, target_version="1.0")
        assert result is data

    def test_missing_format_version_defaults_to_1_0(self):
        data = {"name": "test"}
        result = migrate_metadata(data, target_version="1.0")
        assert result is data  # no migration needed, 1.0 is default


class TestGetMigrationChain:
    def test_no_path_raises(self):
        with pytest.raises(ConfigurationFileError, match="No migration path"):
            get_migration_chain("0.5", "1.0")

    def test_same_version_returns_empty(self):
        chain = get_migration_chain("1.0", "1.0")
        assert chain == []

    def test_single_step(self):
        _register("1.0", "1.1")
        chain = get_migration_chain("1.0", "1.1")
        assert len(chain) == 1
        assert chain[0].from_version == "1.0"
        assert chain[0].to_version == "1.1"

    def test_multi_step(self):
        _register("1.0", "1.1")
        _register("1.1", "1.2")
        _register("1.2", "2.0")
        chain = get_migration_chain("1.0", "2.0")
        assert len(chain) == 3
        assert [m.to_version for m in chain] == ["1.1", "1.2", "2.0"]

    def test_partial_path_raises(self):
        _register("1.0", "1.1")
        # No migration from 1.1 to 2.0
        with pytest.raises(ConfigurationFileError, match="stuck at"):
            get_migration_chain("1.0", "2.0")

    def test_circular_migration_detected(self):
        _register("1.0", "1.1")
        _register("1.1", "1.0")  # circular!
        with pytest.raises(ConfigurationFileError, match="Circular migration"):
            get_migration_chain("1.0", "2.0")


class TestRegisterMigrationDecorator:
    def test_decorator_registers_migration(self):
        @register_migration("0.8", "0.9", description="test migration")
        def upgrade(data):
            data["upgraded"] = True
            return data

        assert any(m.from_version == "0.8" and m.to_version == "0.9" for m in _MIGRATIONS)
        # Verify the function still works
        result = upgrade({"name": "test"})
        assert result["upgraded"] is True

    def test_decorator_preserves_function(self):
        @register_migration("0.7", "0.8")
        def my_func(data):
            return data

        assert callable(my_func)


class TestStateManagerMigration:
    """Test migration integration in StateManager.read_scene()."""

    def test_backup_restored_on_failure(self, state_manager, sample_scene):
        """If migration fails, original file should be restored."""
        state_manager.write_scene(sample_scene)

        # Modify the metadata to have an old version with no migration path
        meta_path = state_manager._scene_metadata_path(sample_scene.name)
        with open(meta_path) as f:
            data = json.load(f)
        data["format_version"] = "0.1"
        with open(meta_path, "w") as f:
            json.dump(data, f)

        with open(meta_path) as f:
            original_content = f.read()

        with pytest.raises(ConfigurationFileError):
            state_manager.read_scene(sample_scene.name)

        # File should be restored to original
        with open(meta_path) as f:
            assert f.read() == original_content
        # Backup should be cleaned up
        assert not os.path.exists(meta_path + ".bak")

    def test_backup_removed_on_success(self, state_manager, sample_scene):
        """After successful migration, .bak file should be cleaned up."""

        def upgrade(data):
            data["migrated"] = True
            return data

        _register("0.9", "1.0", upgrade)

        state_manager.write_scene(sample_scene)

        # Modify metadata to old version
        meta_path = state_manager._scene_metadata_path(sample_scene.name)
        with open(meta_path) as f:
            data = json.load(f)
        data["format_version"] = "0.9"
        with open(meta_path, "w") as f:
            json.dump(data, f)

        scene = state_manager.read_scene(sample_scene.name)
        assert scene is not None
        assert not os.path.exists(meta_path + ".bak")

        # Verify the migrated data was written
        with open(meta_path) as f:
            saved = json.load(f)
        assert saved["format_version"] == "1.0"

    def test_current_version_no_migration(self, state_manager, sample_scene):
        """Scene at current version should load without migration."""
        state_manager.write_scene(sample_scene)
        scene = state_manager.read_scene(sample_scene.name)
        assert scene.name == sample_scene.name
        meta_path = state_manager._scene_metadata_path(sample_scene.name)
        assert not os.path.exists(meta_path + ".bak")
