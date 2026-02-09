"""Tests for core.scene_manager — CRUD, state machine, app management."""

import pytest
import yaml

from core.exceptions import (
    ConfigurationFileError,
    DuplicateName,
    InvalidStateTransition,
    SceneNotFound,
)
from core.models import (
    AppSource,
    ContainerInfo,
    Scene,
    SceneState,
)

# --- Load / sync ---


class TestLoadAllScenes:
    def test_discovers_and_caches(self, scene_manager, state_manager, mock_engine):
        # Write a scene to disk first
        scene = Scene(name="test-scene", image="ubuntu:24.04")
        state_manager.write_scene(scene)

        scene_manager.load_all_scenes()
        loaded = scene_manager.list_scenes()
        assert len(loaded) == 1
        assert loaded[0].name == "test-scene"

    def test_empty_when_no_scenes(self, scene_manager):
        scene_manager.load_all_scenes()
        assert scene_manager.list_scenes() == []

    def test_reconcile_writes_on_change(self, scene_manager, state_manager, mock_engine):
        """When reconciliation detects changes, write_scene is called."""
        scene = Scene(
            name="recon-load",
            image="ubuntu:24.04",
            applications=[],
            additional_packages=["vim"],  # in INI but not in metadata apps
        )
        state_manager.write_scene(scene)

        scene_manager.load_all_scenes()
        loaded = scene_manager.list_scenes()
        assert len(loaded) == 1
        # vim should have been reconciled into applications
        app_ids = {a.id for a in loaded[0].applications}
        assert "vim" in app_ids

    def test_load_error_skips_scene(self, scene_manager, state_manager, mock_engine):
        """A scene that fails to load is skipped, not crashing the whole load."""

        # Create a valid scene
        scene = Scene(name="good-scene", image="ubuntu:24.04")
        state_manager.write_scene(scene)

        # Create a corrupt metadata file
        meta_path = state_manager._scene_metadata_path("bad-scene")
        with open(meta_path, "w") as f:
            f.write("{invalid json")

        scene_manager.load_all_scenes()
        loaded = scene_manager.list_scenes()
        # Only the good scene should be loaded
        assert len(loaded) == 1
        assert loaded[0].name == "good-scene"


class TestSyncRuntimeState:
    def test_running_container(self, scene_manager, mock_engine):
        mock_engine.container_exists.return_value = True
        mock_engine.get_container_status.return_value = ContainerInfo(
            id="abc", name="test", status="running", image="ubuntu"
        )
        scene = scene_manager.create_scene("test")
        scene_manager._sync_runtime_state(scene)
        assert scene.state == SceneState.RUNNING

    def test_stopped_container(self, scene_manager, mock_engine):
        mock_engine.container_exists.return_value = True
        mock_engine.get_container_status.return_value = ContainerInfo(
            id="abc", name="test", status="exited", image="ubuntu"
        )
        scene = scene_manager.create_scene("test")
        scene_manager._sync_runtime_state(scene)
        assert scene.state == SceneState.STOPPED

    def test_no_container(self, scene_manager, mock_engine):
        mock_engine.container_exists.return_value = False
        scene = scene_manager.create_scene("test")
        scene_manager._sync_runtime_state(scene)
        assert scene.state == SceneState.STOPPED

    def test_error_defaults_to_stopped(self, scene_manager, mock_engine):
        mock_engine.container_exists.side_effect = Exception("network error")
        scene = scene_manager.create_scene("test")
        scene_manager._sync_runtime_state(scene)
        assert scene.state == SceneState.STOPPED


# --- CRUD ---


class TestSceneCRUD:
    def test_create_scene(self, scene_manager):
        scene = scene_manager.create_scene("new-scene", play_id="pid", image="fedora:40")
        assert scene.name == "new-scene"
        assert scene.play_id == "pid"
        assert scene.image == "fedora:40"

    def test_create_duplicate_raises(self, scene_manager):
        scene_manager.create_scene("dup")
        with pytest.raises(DuplicateName):
            scene_manager.create_scene("dup")

    def test_get_scene_by_id(self, scene_manager):
        scene = scene_manager.create_scene("by-id")
        fetched = scene_manager.get_scene(scene.id)
        assert fetched.name == "by-id"

    def test_get_scene_not_found(self, scene_manager):
        with pytest.raises(SceneNotFound):
            scene_manager.get_scene("nonexistent-id")

    def test_get_scene_by_name(self, scene_manager):
        scene_manager.create_scene("by-name")
        fetched = scene_manager.get_scene_by_name("by-name")
        assert fetched.name == "by-name"

    def test_get_scene_by_name_not_found(self, scene_manager):
        with pytest.raises(SceneNotFound):
            scene_manager.get_scene_by_name("missing")

    def test_list_scenes_all(self, scene_manager):
        scene_manager.create_scene("a")
        scene_manager.create_scene("b")
        assert len(scene_manager.list_scenes()) == 2

    def test_list_scenes_by_play(self, scene_manager):
        _s1 = scene_manager.create_scene("s1", play_id="p1")
        _s2 = scene_manager.create_scene("s2", play_id="p2")
        result = scene_manager.list_scenes(play_id="p1")
        assert len(result) == 1
        assert result[0].name == "s1"

    def test_update_scene(self, scene_manager):
        scene = scene_manager.create_scene("update-me")
        scene.icon = "custom-icon"
        scene_manager.update_scene(scene)
        fetched = scene_manager.get_scene(scene.id)
        assert fetched.icon == "custom-icon"

    def test_delete_scene(self, scene_manager):
        scene = scene_manager.create_scene("delete-me")
        name = scene_manager.delete_scene(scene.id)
        assert name == "delete-me"
        with pytest.raises(SceneNotFound):
            scene_manager.get_scene(scene.id)

    def test_delete_scene_not_found(self, scene_manager):
        with pytest.raises(SceneNotFound):
            scene_manager.delete_scene("bad-id")


# --- Clone ---


class TestCloneScene:
    def test_clone_basic(self, scene_manager):
        source = scene_manager.create_scene("original", image="fedora:40")
        clone = scene_manager.clone_scene(source.id, "clone-1")
        assert clone.name == "clone-1"
        assert clone.id != source.id
        assert clone.image == "fedora:40"
        assert clone.play_id == source.play_id

    def test_clone_deep_copies_apps(self, scene_manager):
        source = scene_manager.create_scene("src")
        scene_manager.add_application(source.id, "vim")
        clone = scene_manager.clone_scene(source.id, "dst")
        # Modify clone apps to ensure they're independent
        assert len(clone.applications) == 1
        clone.applications[0].autolaunch = False
        assert source.applications[0].autolaunch is True

    def test_clone_duplicate_name_raises(self, scene_manager):
        source = scene_manager.create_scene("src2")
        scene_manager.create_scene("taken")
        with pytest.raises(DuplicateName):
            scene_manager.clone_scene(source.id, "taken")


# --- State machine ---


class TestStateMachine:
    @pytest.mark.parametrize(
        "from_state,to_state",
        [
            (SceneState.STOPPED, SceneState.STARTING),
            (SceneState.STOPPED, SceneState.UPDATING),
            (SceneState.STOPPED, SceneState.ERROR),
            (SceneState.STARTING, SceneState.RUNNING),
            (SceneState.STARTING, SceneState.ERROR),
            (SceneState.RUNNING, SceneState.STOPPING),
            (SceneState.RUNNING, SceneState.UPDATING),
            (SceneState.RUNNING, SceneState.ERROR),
            (SceneState.STOPPING, SceneState.STOPPED),
            (SceneState.STOPPING, SceneState.ERROR),
            (SceneState.UPDATING, SceneState.STOPPED),
            (SceneState.UPDATING, SceneState.STARTING),
            (SceneState.UPDATING, SceneState.ERROR),
            (SceneState.ERROR, SceneState.STOPPED),
            (SceneState.ERROR, SceneState.STARTING),
        ],
    )
    def test_valid_transition(self, scene_manager, from_state, to_state):
        scene = scene_manager.create_scene(f"trans-{from_state.value}-{to_state.value}")
        scene.state = from_state  # force state for testing
        scene_manager.transition_state(scene.id, to_state)
        assert scene.state == to_state

    @pytest.mark.parametrize(
        "from_state,to_state",
        [
            (SceneState.STOPPED, SceneState.RUNNING),
            (SceneState.STOPPED, SceneState.STOPPING),
            (SceneState.STARTING, SceneState.STOPPED),
            (SceneState.STARTING, SceneState.STOPPING),
            (SceneState.RUNNING, SceneState.STARTING),
            (SceneState.RUNNING, SceneState.STOPPED),
            (SceneState.STOPPING, SceneState.RUNNING),
            (SceneState.STOPPING, SceneState.STARTING),
            (SceneState.ERROR, SceneState.RUNNING),
            (SceneState.ERROR, SceneState.STOPPING),
        ],
    )
    def test_invalid_transition(self, scene_manager, from_state, to_state):
        scene = scene_manager.create_scene(f"bad-{from_state.value}-{to_state.value}")
        scene.state = from_state
        with pytest.raises(InvalidStateTransition):
            scene_manager.transition_state(scene.id, to_state)

    def test_error_sets_message(self, scene_manager):
        scene = scene_manager.create_scene("err-msg")
        scene_manager.transition_state(scene.id, SceneState.ERROR, error_message="boom")
        assert scene.error_message == "boom"

    def test_transition_out_of_error_clears_message(self, scene_manager):
        scene = scene_manager.create_scene("err-clear")
        scene_manager.transition_state(scene.id, SceneState.ERROR, error_message="boom")
        scene_manager.transition_state(scene.id, SceneState.STOPPED)
        assert scene.error_message is None

    def test_dismiss_error(self, scene_manager):
        scene = scene_manager.create_scene("dismiss")
        scene_manager.transition_state(scene.id, SceneState.ERROR, error_message="oops")
        scene_manager.dismiss_error(scene.id)
        assert scene.state == SceneState.STOPPED
        assert scene.error_message is None

    def test_dismiss_error_noop_if_not_error(self, scene_manager):
        scene = scene_manager.create_scene("no-dismiss")
        scene_manager.dismiss_error(scene.id)
        assert scene.state == SceneState.STOPPED


# --- App management ---


class TestAppManagement:
    def test_add_application(self, scene_manager):
        scene = scene_manager.create_scene("app-add")
        scene_manager.add_application(scene.id, "vim")
        assert len(scene.applications) == 1
        assert scene.applications[0].id == "vim"

    def test_add_application_idempotent(self, scene_manager):
        scene = scene_manager.create_scene("app-dup")
        scene_manager.add_application(scene.id, "vim")
        scene_manager.add_application(scene.id, "vim")  # should be no-op
        assert len(scene.applications) == 1

    def test_add_apt_app_updates_packages(self, scene_manager):
        scene = scene_manager.create_scene("app-pkg")
        scene_manager.add_application(scene.id, "git", source=AppSource.APT)
        assert "git" in scene.additional_packages

    def test_add_non_apt_app_no_packages(self, scene_manager):
        scene = scene_manager.create_scene("app-flat")
        scene_manager.add_application(scene.id, "firefox", source=AppSource.FLATPAK)
        assert "firefox" not in scene.additional_packages

    def test_remove_application(self, scene_manager):
        scene = scene_manager.create_scene("app-rm")
        scene_manager.add_application(scene.id, "vim")
        scene_manager.remove_application(scene.id, "vim")
        assert len(scene.applications) == 0

    def test_remove_syncs_packages(self, scene_manager):
        scene = scene_manager.create_scene("app-rm-pkg")
        scene_manager.add_application(scene.id, "vim", source=AppSource.APT)
        scene_manager.remove_application(scene.id, "vim")
        assert "vim" not in scene.additional_packages

    def test_remove_nonexistent_noop(self, scene_manager):
        scene = scene_manager.create_scene("app-rm-none")
        scene_manager.remove_application(scene.id, "nonexistent")  # no error

    def test_toggle_autolaunch(self, scene_manager):
        scene = scene_manager.create_scene("app-toggle")
        scene_manager.add_application(scene.id, "vim")
        result = scene_manager.toggle_autolaunch(scene.id, "vim")
        assert result is False
        result = scene_manager.toggle_autolaunch(scene.id, "vim")
        assert result is True

    def test_toggle_autolaunch_missing_app(self, scene_manager):
        scene = scene_manager.create_scene("app-toggle-bad")
        with pytest.raises(SceneNotFound):
            scene_manager.toggle_autolaunch(scene.id, "missing")

    def test_get_autolaunch_apps(self, scene_manager):
        scene = scene_manager.create_scene("app-auto")
        scene_manager.add_application(scene.id, "vim", autolaunch=True)
        scene_manager.add_application(scene.id, "git", autolaunch=False)
        auto = scene_manager.get_autolaunch_apps(scene.id)
        assert len(auto) == 1
        assert auto[0].id == "vim"

    def test_has_pending_changes(self, scene_manager):
        scene = scene_manager.create_scene("app-pending")
        assert scene.has_pending_changes is False
        scene_manager.add_application(scene.id, "vim")
        assert scene.has_pending_changes is True


class TestOnTheFlyInstallation:
    def test_install_now_when_running(self, scene_manager, mock_engine):
        scene = scene_manager.create_scene("fly-install")
        scene.state = SceneState.RUNNING
        mock_engine.install_package.return_value = None
        mock_engine.export_application.return_value = None

        scene_manager.add_application(scene.id, "git", install_now=True)
        mock_engine.install_package.assert_called_once_with("fly-install", "git", source="apt")
        mock_engine.export_application.assert_called_once_with("fly-install", "git")

    def test_install_now_when_stopped_skips_install(self, scene_manager, mock_engine):
        scene = scene_manager.create_scene("fly-stopped")
        scene.state = SceneState.STOPPED

        scene_manager.add_application(scene.id, "git", install_now=True)
        mock_engine.install_package.assert_not_called()

    def test_install_now_failure_reverts_config(self, scene_manager, mock_engine):
        from core.exceptions import PackageInstallationFailed

        scene = scene_manager.create_scene("fly-fail")
        scene.state = SceneState.RUNNING
        mock_engine.install_package.side_effect = PackageInstallationFailed("not found")

        with pytest.raises(PackageInstallationFailed):
            scene_manager.add_application(scene.id, "badpkg", install_now=True)

        # Config should be reverted
        assert len(scene.applications) == 0
        assert "badpkg" not in scene.additional_packages

    def test_install_now_without_flag_skips(self, scene_manager, mock_engine):
        scene = scene_manager.create_scene("no-fly")
        scene.state = SceneState.RUNNING

        scene_manager.add_application(scene.id, "git", install_now=False)
        mock_engine.install_package.assert_not_called()

    def test_uninstall_now_when_running(self, scene_manager, mock_engine):
        scene = scene_manager.create_scene("fly-remove")
        scene.state = SceneState.RUNNING
        scene_manager.add_application(scene.id, "vim")
        mock_engine.unexport_application.return_value = None
        mock_engine.remove_package.return_value = None

        scene_manager.remove_application(scene.id, "vim", uninstall_now=True)
        mock_engine.unexport_application.assert_called_once_with("fly-remove", "vim")
        mock_engine.remove_package.assert_called_once_with("fly-remove", "vim", source="apt")

    def test_uninstall_now_when_stopped_skips(self, scene_manager, mock_engine):
        scene = scene_manager.create_scene("fly-rm-stopped")
        scene_manager.add_application(scene.id, "vim")

        scene_manager.remove_application(scene.id, "vim", uninstall_now=True)
        mock_engine.unexport_application.assert_not_called()
        mock_engine.remove_package.assert_not_called()

    def test_uninstall_failure_does_not_raise(self, scene_manager, mock_engine):
        scene = scene_manager.create_scene("fly-rm-fail")
        scene.state = SceneState.RUNNING
        scene_manager.add_application(scene.id, "vim")
        mock_engine.unexport_application.side_effect = Exception("unexport failed")

        # Should not raise — removal from config still succeeds
        scene_manager.remove_application(scene.id, "vim", uninstall_now=True)
        assert len(scene.applications) == 0


# --- Export / Import ---


class TestExportScene:
    def test_produces_valid_yaml(self, scene_manager, tmp_path):
        scene = scene_manager.create_scene("export-test", image="fedora:40")
        out = str(tmp_path / "export.yml")
        scene_manager.export_scene(scene.id, out)

        with open(out) as f:
            doc = yaml.safe_load(f)
        assert doc["podium_export_version"] == "1.0"
        assert "exported_by" in doc
        assert "scene_metadata" in doc
        assert "container_definition" in doc

    def test_excludes_installation_specific_fields(self, scene_manager, tmp_path):
        scene = scene_manager.create_scene("export-strip", play_id="play-123")
        out = str(tmp_path / "export.yml")
        scene_manager.export_scene(scene.id, out)

        with open(out) as f:
            doc = yaml.safe_load(f)
        meta = doc["scene_metadata"]
        assert "id" not in meta
        assert "play_id" not in meta
        assert "format_version" not in meta

    def test_includes_apps_and_workspace(self, scene_manager, tmp_path):
        scene = scene_manager.create_scene("export-apps")
        scene_manager.add_application(scene.id, "vim", source=AppSource.APT)
        out = str(tmp_path / "export.yml")
        scene_manager.export_scene(scene.id, out)

        with open(out) as f:
            doc = yaml.safe_load(f)
        meta = doc["scene_metadata"]
        assert len(meta["applications"]) == 1
        assert meta["applications"][0]["id"] == "vim"
        assert "workspace" in meta

    def test_includes_container_definition(self, scene_manager, tmp_path):
        scene = scene_manager.create_scene("export-container", image="alpine:3.19")
        scene.additional_packages = ["vim", "git"]
        scene.init_hooks = ["echo hello"]
        scene.volumes = ["/home:/home"]
        scene_manager.update_scene(scene)

        out = str(tmp_path / "export.yml")
        scene_manager.export_scene(scene.id, out)

        with open(out) as f:
            doc = yaml.safe_load(f)
        container = doc["container_definition"]
        assert container["image"] == "alpine:3.19"
        assert "vim" in container["additional_packages"]
        assert "echo hello" in container["init_hooks"]

    def test_returns_absolute_path(self, scene_manager, tmp_path):
        scene = scene_manager.create_scene("export-path")
        out = str(tmp_path / "export.yml")
        result = scene_manager.export_scene(scene.id, out)
        assert result == out


class TestImportScene:
    def _write_export(self, path, meta=None, container=None, version="1.0"):
        doc = {
            "podium_export_version": version,
            "exported_by": "Podium v0.1.0",
            "scene_metadata": meta
            or {
                "name": "imported",
                "icon": "application-x-executable",
                "applications": [],
                "environment_variables": {},
                "workspace": {"mode": "dynamic-new"},
            },
            "container_definition": container or {"image": "ubuntu:24.04"},
        }
        path.write_text(yaml.dump(doc, default_flow_style=False))
        return path

    def test_roundtrip(self, scene_manager, tmp_path):
        """Export then import preserves scene data."""
        original = scene_manager.create_scene("roundtrip", image="fedora:40")
        scene_manager.add_application(original.id, "vim")
        original.environment_variables = {"FOO": "bar"}
        original.volumes = ["/data:/data"]
        scene_manager.update_scene(original)

        export_path = str(tmp_path / "roundtrip.yml")
        scene_manager.export_scene(original.id, export_path)

        # Delete the original before importing
        scene_manager.delete_scene(original.id)

        imported = scene_manager.import_scene(export_path)
        assert imported.name == "roundtrip"
        assert imported.image == "fedora:40"
        assert len(imported.applications) == 1
        assert imported.applications[0].id == "vim"
        assert imported.environment_variables == {"FOO": "bar"}
        assert imported.volumes == ["/data:/data"]

    def test_generates_new_uuid(self, scene_manager, tmp_path):
        original = scene_manager.create_scene("uuid-test")
        export_path = str(tmp_path / "uuid.yml")
        scene_manager.export_scene(original.id, export_path)
        scene_manager.delete_scene(original.id)

        imported = scene_manager.import_scene(export_path)
        assert imported.id != original.id

    def test_conflict_cancel_raises(self, scene_manager, tmp_path):
        scene_manager.create_scene("dup-name")
        yml = self._write_export(
            tmp_path / "dup.yml",
            meta={
                "name": "dup-name",
                "applications": [],
                "environment_variables": {},
                "workspace": {"mode": "dynamic-new"},
            },
        )
        with pytest.raises(DuplicateName):
            scene_manager.import_scene(str(yml), conflict="cancel")

    def test_conflict_overwrite(self, scene_manager, tmp_path):
        existing = scene_manager.create_scene("overwrite-me", image="old:1.0")
        old_id = existing.id
        yml = self._write_export(
            tmp_path / "overwrite.yml",
            meta={
                "name": "overwrite-me",
                "applications": [],
                "environment_variables": {},
                "workspace": {"mode": "dynamic-new"},
            },
            container={"image": "new:2.0"},
        )
        imported = scene_manager.import_scene(str(yml), conflict="overwrite")
        assert imported.name == "overwrite-me"
        assert imported.image == "new:2.0"
        assert imported.id != old_id
        # Old scene should be gone
        with pytest.raises(SceneNotFound):
            scene_manager.get_scene(old_id)

    def test_conflict_rename(self, scene_manager, tmp_path):
        scene_manager.create_scene("rename-me")
        yml = self._write_export(
            tmp_path / "rename.yml",
            meta={
                "name": "rename-me",
                "applications": [],
                "environment_variables": {},
                "workspace": {"mode": "dynamic-new"},
            },
        )
        imported = scene_manager.import_scene(str(yml), conflict="rename")
        assert imported.name == "rename-me (1)"

    def test_conflict_rename_increments(self, scene_manager, tmp_path):
        scene_manager.create_scene("inc")
        scene_manager.create_scene("inc (1)")
        yml = self._write_export(
            tmp_path / "inc.yml",
            meta={
                "name": "inc",
                "applications": [],
                "environment_variables": {},
                "workspace": {"mode": "dynamic-new"},
            },
        )
        imported = scene_manager.import_scene(str(yml), conflict="rename")
        assert imported.name == "inc (2)"

    def test_invalid_yaml_raises(self, scene_manager, tmp_path):
        bad = tmp_path / "bad.yml"
        bad.write_text(": : : not valid yaml [[[")
        with pytest.raises(ConfigurationFileError):
            scene_manager.import_scene(str(bad))

    def test_missing_version_raises(self, scene_manager, tmp_path):
        no_ver = tmp_path / "nover.yml"
        no_ver.write_text(yaml.dump({"scene_metadata": {}, "container_definition": {}}))
        with pytest.raises(ConfigurationFileError, match="missing podium_export_version"):
            scene_manager.import_scene(str(no_ver))

    def test_unsupported_version_raises(self, scene_manager, tmp_path):
        yml = self._write_export(tmp_path / "v2.yml", version="2.0")
        with pytest.raises(ConfigurationFileError, match="Unsupported export version"):
            scene_manager.import_scene(str(yml))

    def test_missing_file_raises(self, scene_manager, tmp_path):
        with pytest.raises(ConfigurationFileError):
            scene_manager.import_scene(str(tmp_path / "nonexistent.yml"))

    def test_assigns_play_id(self, scene_manager, tmp_path):
        yml = self._write_export(tmp_path / "play.yml")
        imported = scene_manager.import_scene(str(yml), play_id="my-play-id")
        assert imported.play_id == "my-play-id"

    def test_imports_with_volumes(self, scene_manager, tmp_path):
        yml = self._write_export(
            tmp_path / "vols.yml",
            container={
                "image": "ubuntu:24.04",
                "volumes": "/home:/home\n/tmp:/tmp",
            },
        )
        imported = scene_manager.import_scene(str(yml))
        assert "/home:/home" in imported.volumes
        assert "/tmp:/tmp" in imported.volumes

    def test_imports_empty_name_raises(self, scene_manager, tmp_path):
        yml = self._write_export(
            tmp_path / "empty.yml",
            meta={
                "name": "",
                "applications": [],
                "environment_variables": {},
                "workspace": {"mode": "dynamic-new"},
            },
        )
        with pytest.raises(ConfigurationFileError, match="scene name is empty"):
            scene_manager.import_scene(str(yml))

    def test_missing_metadata_section_raises(self, scene_manager, tmp_path):
        """Import file without scene_metadata dict raises error."""
        yml = tmp_path / "no_meta.yml"
        doc = {
            "podium_export_version": "1.0",
            "exported_by": "test",
            "scene_metadata": "not a dict",
            "container_definition": {"image": "ubuntu:24.04"},
        }
        yml.write_text(yaml.dump(doc))
        with pytest.raises(ConfigurationFileError, match="missing scene_metadata"):
            scene_manager.import_scene(str(yml))

    def test_missing_container_definition_raises(self, scene_manager, tmp_path):
        """Import file without container_definition dict raises error."""
        yml = tmp_path / "no_container.yml"
        doc = {
            "podium_export_version": "1.0",
            "exported_by": "test",
            "scene_metadata": {"name": "test", "applications": [], "environment_variables": {}},
            "container_definition": None,
        }
        yml.write_text(yaml.dump(doc))
        with pytest.raises(ConfigurationFileError, match="missing scene_metadata"):
            scene_manager.import_scene(str(yml))
