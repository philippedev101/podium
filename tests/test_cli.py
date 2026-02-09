"""Tests for cli.main — argument parsing, output format, error handling."""

import json
from unittest.mock import MagicMock, patch

import pytest

from cli.main import (
    _confirm,
    _format_bytes,
    _print_table,
    build_parser,
    cmd_logs,
    cmd_play_create,
    cmd_play_delete,
    cmd_play_list,
    cmd_play_rename,
    cmd_play_reorder,
    cmd_scene_add_app,
    cmd_scene_clone,
    cmd_scene_create,
    cmd_scene_delete,
    cmd_scene_disable_app,
    cmd_scene_dismiss_error,
    cmd_scene_enable_app,
    cmd_scene_exec,
    cmd_scene_export,
    cmd_scene_import,
    cmd_scene_list,
    cmd_scene_remove_app,
    cmd_scene_restart,
    cmd_scene_set_env,
    cmd_scene_start,
    cmd_scene_status,
    cmd_scene_stop,
    cmd_scene_unset_env,
    main,
)
from core.models import Application, AppSource, Play, Scene, SceneState


@pytest.fixture
def mock_mgr():
    mgr = MagicMock()
    mgr.plays.list_plays.return_value = [
        Play(id="p1", name="dev", order=0),
        Play(id="p2", name="staging", order=1),
    ]
    mgr.scenes.list_scenes.return_value = [
        Scene(
            id="s1", name="my-scene", play_id="p1", state=SceneState.STOPPED, image="ubuntu:24.04"
        ),
    ]
    mgr.scenes.get_scene_by_name.return_value = Scene(
        id="s1",
        name="my-scene",
        play_id="p1",
        state=SceneState.STOPPED,
        image="ubuntu:24.04",
        applications=[Application(id="vim", source=AppSource.APT, autolaunch=True)],
    )
    mgr.plays.get_play.return_value = Play(id="p1", name="dev", order=0)
    mgr.create_play.return_value = Play(id="p1", name="new-play", order=0)
    mgr.rename_play.return_value = Play(id="p1", name="renamed", order=0)
    mgr.create_scene.return_value = Scene(id="s2", name="new-scene", image="ubuntu:24.04")
    mgr.clone_scene.return_value = Scene(id="s3", name="clone-scene", image="ubuntu:24.04")
    mgr.reorder_plays.return_value = [
        Play(id="p2", name="staging", order=0),
        Play(id="p1", name="dev", order=1),
    ]
    return mgr


def make_args(**kwargs):
    """Create a namespace object simulating parsed args."""
    defaults = {"json": False, "verbose": False, "quiet": False, "yes": False}
    defaults.update(kwargs)
    return type("Args", (), defaults)()


# --- Parser ---


class TestBuildParser:
    def test_produces_parser(self):
        parser = build_parser()
        assert parser is not None

    def test_parse_play_list(self):
        parser = build_parser()
        args = parser.parse_args(["play", "list"])
        assert args.command == "play"
        assert args.subcommand == "list"

    def test_parse_scene_create(self):
        parser = build_parser()
        args = parser.parse_args(["scene", "create", "my-scene", "--image", "fedora:40"])
        assert args.command == "scene"
        assert args.subcommand == "create"
        assert args.name == "my-scene"
        assert args.image == "fedora:40"

    def test_parse_global_json_flag(self):
        parser = build_parser()
        args = parser.parse_args(["play", "list", "--json"])
        assert args.json is True

    def test_parse_yes_flag(self):
        parser = build_parser()
        args = parser.parse_args(["play", "delete", "--yes", "my-play"])
        assert args.yes is True

    def test_parse_quiet_flag(self):
        parser = build_parser()
        args = parser.parse_args(["play", "list", "-q"])
        assert args.quiet is True
        assert args.verbose is False

    def test_parse_verbose_flag(self):
        parser = build_parser()
        args = parser.parse_args(["play", "list", "-v"])
        assert args.verbose is True
        assert args.quiet is False

    def test_quiet_and_verbose_mutually_exclusive(self):
        parser = build_parser()
        with pytest.raises(SystemExit):
            parser.parse_args(["play", "list", "-v", "-q"])

    def test_parse_add_app_install_now(self):
        parser = build_parser()
        args = parser.parse_args(["scene", "add-app", "my-scene", "--name", "git", "--install-now"])
        assert args.install_now is True

    def test_parse_remove_app_uninstall_now(self):
        parser = build_parser()
        args = parser.parse_args(
            ["scene", "remove-app", "my-scene", "--name", "vim", "--uninstall-now"]
        )
        assert args.uninstall_now is True


# --- Play commands ---


class TestPlayList:
    def test_table_output(self, mock_mgr, capsys):
        args = make_args()
        result = cmd_play_list(mock_mgr, args)
        assert result == 0
        output = capsys.readouterr().out
        assert "dev" in output
        assert "staging" in output

    def test_json_output(self, mock_mgr, capsys):
        args = make_args(json=True)
        result = cmd_play_list(mock_mgr, args)
        assert result == 0
        data = json.loads(capsys.readouterr().out)
        assert isinstance(data, list)
        assert data[0]["name"] == "dev"

    def test_empty_list(self, mock_mgr, capsys):
        mock_mgr.plays.list_plays.return_value = []
        mock_mgr.scenes.list_scenes.return_value = []
        args = make_args()
        result = cmd_play_list(mock_mgr, args)
        assert result == 0
        assert "No plays" in capsys.readouterr().out


class TestPlayCreate:
    def test_success(self, mock_mgr, capsys):
        args = make_args(name="new-play")
        result = cmd_play_create(mock_mgr, args)
        assert result == 0
        assert "Created play" in capsys.readouterr().out

    def test_json(self, mock_mgr, capsys):
        args = make_args(name="new-play", json=True)
        _result = cmd_play_create(mock_mgr, args)
        data = json.loads(capsys.readouterr().out)
        assert data["name"] == "new-play"


class TestPlayRename:
    def test_success(self, mock_mgr, capsys):
        args = make_args(old_name="old", new_name="new")
        result = cmd_play_rename(mock_mgr, args)
        assert result == 0
        assert "Renamed" in capsys.readouterr().out


class TestPlayDelete:
    def test_with_yes(self, mock_mgr, capsys):
        args = make_args(name="dev", yes=True)
        result = cmd_play_delete(mock_mgr, args)
        assert result == 0
        assert "Deleted" in capsys.readouterr().out

    def test_aborted(self, mock_mgr, capsys):
        args = make_args(name="dev", yes=False)
        with patch("cli.main.input", return_value="n"):
            result = cmd_play_delete(mock_mgr, args)
        assert result == 1
        assert "Aborted" in capsys.readouterr().out


# --- Scene commands ---


class TestSceneList:
    def test_table_output(self, mock_mgr, capsys):
        args = make_args(play=None)
        result = cmd_scene_list(mock_mgr, args)
        assert result == 0
        output = capsys.readouterr().out
        assert "my-scene" in output

    def test_json_output(self, mock_mgr, capsys):
        args = make_args(play=None, json=True)
        _result = cmd_scene_list(mock_mgr, args)
        data = json.loads(capsys.readouterr().out)
        assert isinstance(data, list)
        assert data[0]["name"] == "my-scene"

    def test_filter_by_play(self, mock_mgr, capsys):
        args = make_args(play="dev")
        result = cmd_scene_list(mock_mgr, args)
        assert result == 0
        mock_mgr.scenes.list_scenes.assert_called_with(play_id="p1")

    def test_empty_list(self, mock_mgr, capsys):
        mock_mgr.scenes.list_scenes.return_value = []
        args = make_args(play=None)
        _result = cmd_scene_list(mock_mgr, args)
        assert "No scenes" in capsys.readouterr().out


class TestSceneCreate:
    def test_success(self, mock_mgr, capsys):
        args = make_args(name="new", play=None, image=None)
        result = cmd_scene_create(mock_mgr, args)
        assert result == 0
        assert "Created scene" in capsys.readouterr().out

    def test_with_image(self, mock_mgr, capsys):
        args = make_args(name="new", play=None, image="fedora:40")
        cmd_scene_create(mock_mgr, args)
        mock_mgr.create_scene.assert_called_with("new", play_id="", image="fedora:40")

    def test_with_play(self, mock_mgr, capsys):
        args = make_args(name="new", play="dev", image=None)
        cmd_scene_create(mock_mgr, args)
        mock_mgr.create_scene.assert_called_with("new", play_id="p1", image="ubuntu:24.04")


class TestSceneStart:
    def test_success(self, mock_mgr, capsys):
        args = make_args(name="my-scene")
        result = cmd_scene_start(mock_mgr, args)
        assert result == 0
        mock_mgr.launch_scene.assert_called_once()

    def test_json(self, mock_mgr, capsys):
        args = make_args(name="my-scene", json=True)
        cmd_scene_start(mock_mgr, args)
        output = capsys.readouterr().out
        # Output has "Starting scene..." then pretty-printed JSON
        # Find the JSON portion by locating the first '{'
        json_start = output.index("{")
        data = json.loads(output[json_start:])
        assert "state" in data


class TestSceneStop:
    def test_success(self, mock_mgr, capsys):
        args = make_args(name="my-scene")
        result = cmd_scene_stop(mock_mgr, args)
        assert result == 0
        mock_mgr.stop_scene.assert_called_once()


class TestSceneDelete:
    def test_with_yes(self, mock_mgr, capsys):
        args = make_args(name="my-scene", yes=True)
        result = cmd_scene_delete(mock_mgr, args)
        assert result == 0
        mock_mgr.delete_scene.assert_called_once()


class TestSceneStatus:
    def test_text_output(self, mock_mgr, capsys):
        args = make_args(name="my-scene")
        result = cmd_scene_status(mock_mgr, args)
        assert result == 0
        output = capsys.readouterr().out
        assert "my-scene" in output
        assert "stopped" in output

    def test_json_output(self, mock_mgr, capsys):
        args = make_args(name="my-scene", json=True)
        _result = cmd_scene_status(mock_mgr, args)
        data = json.loads(capsys.readouterr().out)
        assert data["name"] == "my-scene"
        assert "applications" in data

    def test_shows_applications(self, mock_mgr, capsys):
        args = make_args(name="my-scene")
        cmd_scene_status(mock_mgr, args)
        output = capsys.readouterr().out
        assert "vim" in output
        assert "auto" in output


# --- App commands ---


class TestSceneAddApp:
    def test_success(self, mock_mgr, capsys):
        args = make_args(scene="my-scene", name="git", source=None, install_now=False)
        result = cmd_scene_add_app(mock_mgr, args)
        assert result == 0
        mock_mgr.add_application.assert_called_once()

    def test_with_source(self, mock_mgr, capsys):
        args = make_args(scene="my-scene", name="firefox", source="flatpak", install_now=False)
        cmd_scene_add_app(mock_mgr, args)
        call_args = mock_mgr.add_application.call_args
        assert call_args[1]["source"] == "flatpak"

    def test_install_now(self, mock_mgr, capsys):
        args = make_args(scene="my-scene", name="git", source=None, install_now=True)
        cmd_scene_add_app(mock_mgr, args)
        call_args = mock_mgr.add_application.call_args
        assert call_args[1]["install_now"] is True
        assert "installed" in capsys.readouterr().out.lower()


class TestSceneRemoveApp:
    def test_success(self, mock_mgr, capsys):
        args = make_args(scene="my-scene", name="vim", uninstall_now=False)
        result = cmd_scene_remove_app(mock_mgr, args)
        assert result == 0
        mock_mgr.remove_application.assert_called_once()

    def test_uninstall_now(self, mock_mgr, capsys):
        args = make_args(scene="my-scene", name="vim", uninstall_now=True)
        cmd_scene_remove_app(mock_mgr, args)
        call_args = mock_mgr.remove_application.call_args
        assert call_args[1]["uninstall_now"] is True
        assert "uninstalled" in capsys.readouterr().out.lower()


class TestSceneEnableApp:
    def test_success(self, mock_mgr, capsys):
        args = make_args(scene="my-scene", name="vim")
        result = cmd_scene_enable_app(mock_mgr, args)
        assert result == 0
        assert "Enabled" in capsys.readouterr().out

    def test_app_not_found(self, mock_mgr, capsys):
        args = make_args(scene="my-scene", name="nonexistent")
        result = cmd_scene_enable_app(mock_mgr, args)
        assert result == 1


class TestSceneDisableApp:
    def test_success(self, mock_mgr, capsys):
        # The mock scene has vim with autolaunch=True
        args = make_args(scene="my-scene", name="vim")
        result = cmd_scene_disable_app(mock_mgr, args)
        assert result == 0
        assert "Disabled" in capsys.readouterr().out

    def test_app_not_found(self, mock_mgr, capsys):
        args = make_args(scene="my-scene", name="ghost")
        result = cmd_scene_disable_app(mock_mgr, args)
        assert result == 1


# --- Utility functions ---


class TestConfirm:
    def test_yes_flag(self):
        assert _confirm("delete?", yes=True) is True

    def test_user_yes(self):
        with patch("cli.main.input", return_value="y"):
            assert _confirm("delete?") is True

    def test_user_no(self):
        with patch("cli.main.input", return_value="n"):
            assert _confirm("delete?") is False

    def test_eof(self):
        with patch("cli.main.input", side_effect=EOFError):
            assert _confirm("delete?") is False

    def test_keyboard_interrupt(self):
        with patch("cli.main.input", side_effect=KeyboardInterrupt):
            assert _confirm("delete?") is False


class TestFormatBytes:
    def test_bytes(self):
        assert _format_bytes(500) == "500.0 B"

    def test_kib(self):
        assert _format_bytes(2048) == "2.0 KiB"

    def test_mib(self):
        assert _format_bytes(5 * 1024 * 1024) == "5.0 MiB"

    def test_gib(self):
        assert _format_bytes(2 * 1024 * 1024 * 1024) == "2.0 GiB"

    def test_tib(self):
        assert _format_bytes(2 * 1024 * 1024 * 1024 * 1024) == "2.0 TiB"


class TestPrintTable:
    def test_formats_columns(self, capsys):
        _print_table(["NAME", "AGE"], [["Alice", "30"], ["Bob", "25"]])
        output = capsys.readouterr().out
        assert "Alice" in output
        assert "NAME" in output

    def test_empty_rows(self, capsys):
        _print_table(["NAME"], [])
        assert capsys.readouterr().out == ""


# --- Scene export/import ---


class TestParserExportImport:
    def test_parse_scene_export(self):
        parser = build_parser()
        args = parser.parse_args(["scene", "export", "my-scene"])
        assert args.command == "scene"
        assert args.subcommand == "export"
        assert args.name == "my-scene"

    def test_parse_scene_export_with_output(self):
        parser = build_parser()
        args = parser.parse_args(["scene", "export", "my-scene", "--output", "out.yml"])
        assert args.output == "out.yml"

    def test_parse_scene_import(self):
        parser = build_parser()
        args = parser.parse_args(["scene", "import", "scene.podium.yml"])
        assert args.command == "scene"
        assert args.subcommand == "import"
        assert args.file == "scene.podium.yml"

    def test_parse_scene_import_with_options(self):
        parser = build_parser()
        args = parser.parse_args(
            ["scene", "import", "scene.yml", "--play", "dev", "--conflict", "rename"]
        )
        assert args.play == "dev"
        assert args.conflict == "rename"


class TestSceneExport:
    def test_success(self, mock_mgr, capsys):
        mock_mgr.export_scene.return_value = "/tmp/my-scene.podium.yml"
        args = make_args(name="my-scene", output=None)
        result = cmd_scene_export(mock_mgr, args)
        assert result == 0
        assert "Exported" in capsys.readouterr().out
        mock_mgr.export_scene.assert_called_once()

    def test_custom_output(self, mock_mgr, capsys):
        mock_mgr.export_scene.return_value = "/tmp/custom.yml"
        args = make_args(name="my-scene", output="/tmp/custom.yml")
        cmd_scene_export(mock_mgr, args)
        call_args = mock_mgr.export_scene.call_args
        assert call_args[0][1] == "/tmp/custom.yml"

    def test_json_output(self, mock_mgr, capsys):
        mock_mgr.export_scene.return_value = "/tmp/my-scene.podium.yml"
        args = make_args(name="my-scene", output=None, json=True)
        cmd_scene_export(mock_mgr, args)
        data = json.loads(capsys.readouterr().out)
        assert data["exported"] == "my-scene"
        assert "path" in data


class TestSceneImport:
    def test_success(self, mock_mgr, capsys):
        mock_mgr.import_scene.return_value = Scene(id="new-id", name="imported-scene")
        args = make_args(file="scene.yml", play=None, conflict=None)
        result = cmd_scene_import(mock_mgr, args)
        assert result == 0
        assert "Imported" in capsys.readouterr().out
        mock_mgr.import_scene.assert_called_once_with("scene.yml", play_id="", conflict="cancel")

    def test_with_play_and_conflict(self, mock_mgr, capsys):
        mock_mgr.import_scene.return_value = Scene(id="new-id", name="imported-scene")
        args = make_args(file="scene.yml", play="dev", conflict="rename")
        cmd_scene_import(mock_mgr, args)
        mock_mgr.import_scene.assert_called_once_with("scene.yml", play_id="p1", conflict="rename")

    def test_json_output(self, mock_mgr, capsys):
        mock_mgr.import_scene.return_value = Scene(id="new-id", name="imported-scene")
        args = make_args(file="scene.yml", play=None, conflict=None, json=True)
        cmd_scene_import(mock_mgr, args)
        data = json.loads(capsys.readouterr().out)
        assert data["imported"] == "imported-scene"
        assert data["id"] == "new-id"


# --- Play reorder ---


class TestPlayReorder:
    def test_success(self, mock_mgr, capsys):
        args = make_args(names=["staging", "dev"])
        result = cmd_play_reorder(mock_mgr, args)
        assert result == 0
        output = capsys.readouterr().out
        assert "staging" in output
        assert "dev" in output
        mock_mgr.reorder_plays.assert_called_once_with(["staging", "dev"])

    def test_json(self, mock_mgr, capsys):
        args = make_args(names=["staging", "dev"], json=True)
        cmd_play_reorder(mock_mgr, args)
        data = json.loads(capsys.readouterr().out)
        assert isinstance(data, list)
        assert data[0]["name"] == "staging"


class TestParserPlayReorder:
    def test_parse(self):
        parser = build_parser()
        args = parser.parse_args(["play", "reorder", "staging", "dev"])
        assert args.command == "play"
        assert args.subcommand == "reorder"
        assert args.names == ["staging", "dev"]


# --- Scene clone ---


class TestSceneClone:
    def test_success(self, mock_mgr, capsys):
        args = make_args(name="my-scene", new_name="my-clone")
        result = cmd_scene_clone(mock_mgr, args)
        assert result == 0
        assert "Cloned" in capsys.readouterr().out
        mock_mgr.clone_scene.assert_called_once()

    def test_json(self, mock_mgr, capsys):
        args = make_args(name="my-scene", new_name="my-clone", json=True)
        cmd_scene_clone(mock_mgr, args)
        data = json.loads(capsys.readouterr().out)
        assert data["name"] == "clone-scene"
        assert data["cloned_from"] == "my-scene"


class TestParserSceneClone:
    def test_parse(self):
        parser = build_parser()
        args = parser.parse_args(["scene", "clone", "my-scene", "my-clone"])
        assert args.command == "scene"
        assert args.subcommand == "clone"
        assert args.name == "my-scene"
        assert args.new_name == "my-clone"


# --- Scene restart ---


class TestSceneRestart:
    def test_success(self, mock_mgr, capsys):
        args = make_args(name="my-scene")
        result = cmd_scene_restart(mock_mgr, args)
        assert result == 0
        assert "restarted" in capsys.readouterr().out.lower()
        mock_mgr.restart_scene.assert_called_once()

    def test_json(self, mock_mgr, capsys):
        args = make_args(name="my-scene", json=True)
        cmd_scene_restart(mock_mgr, args)
        output = capsys.readouterr().out
        json_start = output.index("{")
        data = json.loads(output[json_start:])
        assert "state" in data


class TestParserSceneRestart:
    def test_parse(self):
        parser = build_parser()
        args = parser.parse_args(["scene", "restart", "my-scene"])
        assert args.command == "scene"
        assert args.subcommand == "restart"
        assert args.name == "my-scene"


# --- Scene dismiss-error ---


class TestSceneDismissError:
    def test_success(self, mock_mgr, capsys):
        args = make_args(name="my-scene")
        result = cmd_scene_dismiss_error(mock_mgr, args)
        assert result == 0
        assert "Dismissed" in capsys.readouterr().out
        mock_mgr.dismiss_error.assert_called_once()

    def test_json(self, mock_mgr, capsys):
        args = make_args(name="my-scene", json=True)
        cmd_scene_dismiss_error(mock_mgr, args)
        data = json.loads(capsys.readouterr().out)
        assert data["name"] == "my-scene"


class TestParserSceneDismissError:
    def test_parse(self):
        parser = build_parser()
        args = parser.parse_args(["scene", "dismiss-error", "my-scene"])
        assert args.command == "scene"
        assert args.subcommand == "dismiss-error"
        assert args.name == "my-scene"


# --- Scene delete with --delete-container ---


class TestSceneDeleteContainer:
    def test_delete_with_container(self, mock_mgr, capsys):
        args = make_args(name="my-scene", yes=True, delete_container=True)
        result = cmd_scene_delete(mock_mgr, args)
        assert result == 0
        mock_mgr.delete_scene.assert_called_once_with("s1", delete_container=True)
        assert "container also deleted" in capsys.readouterr().out

    def test_delete_without_container(self, mock_mgr, capsys):
        args = make_args(name="my-scene", yes=True, delete_container=False)
        result = cmd_scene_delete(mock_mgr, args)
        assert result == 0
        mock_mgr.delete_scene.assert_called_once_with("s1", delete_container=False)

    def test_json_with_container(self, mock_mgr, capsys):
        args = make_args(name="my-scene", yes=True, delete_container=True, json=True)
        cmd_scene_delete(mock_mgr, args)
        data = json.loads(capsys.readouterr().out)
        assert data["container_deleted"] is True


class TestParserSceneDeleteContainer:
    def test_parse_with_flag(self):
        parser = build_parser()
        args = parser.parse_args(["scene", "delete", "my-scene", "--delete-container"])
        assert args.delete_container is True

    def test_parse_without_flag(self):
        parser = build_parser()
        args = parser.parse_args(["scene", "delete", "my-scene"])
        assert args.delete_container is False


# --- Scene list --state filter ---


class TestSceneListStateFilter:
    def test_filter_by_state(self, mock_mgr, capsys):
        args = make_args(play=None, state="stopped")
        result = cmd_scene_list(mock_mgr, args)
        assert result == 0
        output = capsys.readouterr().out
        assert "my-scene" in output

    def test_filter_no_match(self, mock_mgr, capsys):
        args = make_args(play=None, state="running")
        result = cmd_scene_list(mock_mgr, args)
        assert result == 0
        assert "No scenes" in capsys.readouterr().out

    def test_filter_json(self, mock_mgr, capsys):
        args = make_args(play=None, state="stopped", json=True)
        cmd_scene_list(mock_mgr, args)
        data = json.loads(capsys.readouterr().out)
        assert len(data) == 1
        assert data[0]["state"] == "stopped"


class TestParserSceneListState:
    def test_parse_state_filter(self):
        parser = build_parser()
        args = parser.parse_args(["scene", "list", "--state", "running"])
        assert args.state == "running"

    def test_parse_invalid_state(self):
        parser = build_parser()
        with pytest.raises(SystemExit):
            parser.parse_args(["scene", "list", "--state", "invalid"])


# --- Scene exec ---


class TestSceneExec:
    def test_success(self, mock_mgr, capsys):
        mock_mgr.scenes.get_scene_by_name.return_value = Scene(
            id="s1", name="my-scene", state=SceneState.RUNNING
        )
        mock_mgr.engine.exec_in_distrobox.return_value = (0, "hello world\n")
        args = make_args(name="my-scene", command=["echo", "hello", "world"])
        result = cmd_scene_exec(mock_mgr, args)
        assert result == 0
        assert "hello world" in capsys.readouterr().out

    def test_not_running(self, mock_mgr, capsys):
        args = make_args(name="my-scene", command=["ls"])
        result = cmd_scene_exec(mock_mgr, args)
        assert result == 1
        assert "not running" in capsys.readouterr().err

    def test_nonzero_exit_code(self, mock_mgr, capsys):
        mock_mgr.scenes.get_scene_by_name.return_value = Scene(
            id="s1", name="my-scene", state=SceneState.RUNNING
        )
        mock_mgr.engine.exec_in_distrobox.return_value = (1, "error\n")
        args = make_args(name="my-scene", command=["false"])
        result = cmd_scene_exec(mock_mgr, args)
        assert result == 1

    def test_json_output(self, mock_mgr, capsys):
        mock_mgr.scenes.get_scene_by_name.return_value = Scene(
            id="s1", name="my-scene", state=SceneState.RUNNING
        )
        mock_mgr.engine.exec_in_distrobox.return_value = (0, "output")
        args = make_args(name="my-scene", command=["echo", "hi"], json=True)
        cmd_scene_exec(mock_mgr, args)
        data = json.loads(capsys.readouterr().out)
        assert data["exit_code"] == 0
        assert data["output"] == "output"


class TestParserSceneExec:
    def test_parse(self):
        parser = build_parser()
        args = parser.parse_args(["scene", "exec", "my-scene", "--", "ls", "-la"])
        assert args.name == "my-scene"
        # REMAINDER captures everything after --, including the -- itself
        assert "ls" in args.command
        assert "-la" in args.command

    def test_parse_simple(self):
        parser = build_parser()
        args = parser.parse_args(["scene", "exec", "my-scene", "echo", "hello"])
        assert args.name == "my-scene"
        assert "echo" in args.command


# --- Scene set-env / unset-env ---


class TestSceneSetEnv:
    def test_success(self, mock_mgr, capsys):
        args = make_args(name="my-scene", key="MY_VAR", value="hello")
        result = cmd_scene_set_env(mock_mgr, args)
        assert result == 0
        assert "MY_VAR=hello" in capsys.readouterr().out
        mock_mgr.update_scene.assert_called_once()

    def test_json(self, mock_mgr, capsys):
        args = make_args(name="my-scene", key="FOO", value="bar", json=True)
        cmd_scene_set_env(mock_mgr, args)
        data = json.loads(capsys.readouterr().out)
        assert data["key"] == "FOO"
        assert data["value"] == "bar"


class TestSceneUnsetEnv:
    def test_success(self, mock_mgr, capsys):
        # Set up scene with an env var
        scene = mock_mgr.scenes.get_scene_by_name.return_value
        scene.environment_variables = {"MY_VAR": "val"}
        args = make_args(name="my-scene", key="MY_VAR")
        result = cmd_scene_unset_env(mock_mgr, args)
        assert result == 0
        assert "Removed" in capsys.readouterr().out

    def test_key_not_found(self, mock_mgr, capsys):
        args = make_args(name="my-scene", key="NONEXISTENT")
        result = cmd_scene_unset_env(mock_mgr, args)
        assert result == 1
        assert "not set" in capsys.readouterr().err

    def test_json(self, mock_mgr, capsys):
        scene = mock_mgr.scenes.get_scene_by_name.return_value
        scene.environment_variables = {"KEY": "val"}
        args = make_args(name="my-scene", key="KEY", json=True)
        cmd_scene_unset_env(mock_mgr, args)
        data = json.loads(capsys.readouterr().out)
        assert data["removed"] == "KEY"


class TestParserSceneEnv:
    def test_parse_set_env(self):
        parser = build_parser()
        args = parser.parse_args(["scene", "set-env", "my-scene", "--key", "FOO", "--value", "bar"])
        assert args.subcommand == "set-env"
        assert args.key == "FOO"
        assert args.value == "bar"

    def test_parse_unset_env(self):
        parser = build_parser()
        args = parser.parse_args(["scene", "unset-env", "my-scene", "--key", "FOO"])
        assert args.subcommand == "unset-env"
        assert args.key == "FOO"


# --- Logs command ---


class TestCmdLogs:
    def test_shows_log_lines(self, tmp_path, capsys):
        log_file = tmp_path / "podium" / "podium.log"
        log_file.parent.mkdir(parents=True)
        log_file.write_text("line1\nline2\nline3\n")
        args = make_args(lines=50)
        with patch.dict("os.environ", {"XDG_CACHE_HOME": str(tmp_path)}):
            result = cmd_logs(args)
        assert result == 0
        output = capsys.readouterr().out
        assert "line1" in output
        assert "line3" in output

    def test_limits_lines(self, tmp_path, capsys):
        log_file = tmp_path / "podium" / "podium.log"
        log_file.parent.mkdir(parents=True)
        log_file.write_text("line1\nline2\nline3\nline4\nline5\n")
        args = make_args(lines=2)
        with patch.dict("os.environ", {"XDG_CACHE_HOME": str(tmp_path)}):
            result = cmd_logs(args)
        assert result == 0
        output = capsys.readouterr().out
        assert "line1" not in output
        assert "line4" in output
        assert "line5" in output

    def test_no_log_file(self, tmp_path, capsys):
        args = make_args(lines=50)
        with patch.dict("os.environ", {"XDG_CACHE_HOME": str(tmp_path)}):
            result = cmd_logs(args)
        assert result == 1
        assert "No log file" in capsys.readouterr().err

    def test_json_output(self, tmp_path, capsys):
        log_file = tmp_path / "podium" / "podium.log"
        log_file.parent.mkdir(parents=True)
        log_file.write_text("test\n")
        args = make_args(lines=50, json=True)
        with patch.dict("os.environ", {"XDG_CACHE_HOME": str(tmp_path)}):
            result = cmd_logs(args)
        assert result == 0
        data = json.loads(capsys.readouterr().out)
        assert "log_path" in data


class TestParserLogs:
    def test_parse_logs(self):
        parser = build_parser()
        args = parser.parse_args(["logs"])
        assert args.command == "logs"
        assert args.lines == 50

    def test_parse_logs_with_lines(self):
        parser = build_parser()
        args = parser.parse_args(["logs", "-n", "100"])
        assert args.lines == 100


# --- main() integration ---


class TestMainFunction:
    def test_no_args_returns_1(self):
        with patch("sys.argv", ["podium-cli"]):
            result = main()
        assert result == 1

    def test_logs_command(self, tmp_path):
        log_file = tmp_path / "podium" / "podium.log"
        log_file.parent.mkdir(parents=True)
        log_file.write_text("test line\n")
        with (
            patch("sys.argv", ["podium-cli", "logs"]),
            patch.dict("os.environ", {"XDG_CACHE_HOME": str(tmp_path)}),
        ):
            result = main()
        assert result == 0

    def test_version_command(self):
        with patch("sys.argv", ["podium-cli", "version"]):
            result = main()
        assert result == 0

    def test_subcommand_missing_prints_help(self, capsys):
        with patch("sys.argv", ["podium-cli", "play"]), pytest.raises(SystemExit):
            main()

    def test_startup_error(self, tmp_path):
        with (
            patch("sys.argv", ["podium-cli", "play", "list"]),
            patch.dict("os.environ", {"PODIUM_CONFIG_DIR": str(tmp_path)}),
            patch("core.podium_manager.ContainerEngine") as mock_engine_cls,
        ):
            mock_engine = mock_engine_cls.return_value
            mock_engine.check_podman_available.return_value = False
            result = main()
        assert result == 1

    def test_handler_error_text(self, tmp_path):
        with (
            patch("sys.argv", ["podium-cli", "play", "list"]),
            patch.dict("os.environ", {"PODIUM_CONFIG_DIR": str(tmp_path)}),
            patch("core.podium_manager.ContainerEngine") as mock_engine_cls,
        ):
            mock_engine = mock_engine_cls.return_value
            mock_engine.check_podman_available.return_value = True
            mock_engine.check_distrobox_available.return_value = "1.7.0"
            mock_engine.container_exists.return_value = False
            # PlayManager.list_plays will work since it reads from disk,
            # but let's make it raise from a command handler
            from core.exceptions import PodiumError

            with patch("cli.main._DISPATCH") as mock_dispatch:
                mock_dispatch.get.return_value = MagicMock(side_effect=PodiumError("test error"))
                result = main()
        assert result == 1

    def test_handler_error_json(self, tmp_path, capsys):
        with (
            patch("sys.argv", ["podium-cli", "play", "list", "--json"]),
            patch.dict("os.environ", {"PODIUM_CONFIG_DIR": str(tmp_path)}),
            patch("core.podium_manager.ContainerEngine") as mock_engine_cls,
        ):
            mock_engine = mock_engine_cls.return_value
            mock_engine.check_podman_available.return_value = True
            mock_engine.check_distrobox_available.return_value = "1.7.0"
            mock_engine.container_exists.return_value = False
            from core.exceptions import PodiumError

            with patch("cli.main._DISPATCH") as mock_dispatch:
                mock_dispatch.get.return_value = MagicMock(side_effect=PodiumError("json error"))
                result = main()
        assert result == 1
        output = capsys.readouterr().out
        data = json.loads(output)
        assert data["error"] == "json error"

    def test_startup_error_verbose(self, tmp_path, capsys):
        with (
            patch("sys.argv", ["podium-cli", "play", "list", "-v"]),
            patch.dict("os.environ", {"PODIUM_CONFIG_DIR": str(tmp_path)}),
            patch("core.podium_manager.ContainerEngine") as mock_engine_cls,
        ):
            mock_engine = mock_engine_cls.return_value
            mock_engine.check_podman_available.return_value = False
            result = main()
        assert result == 1
        err = capsys.readouterr().err
        assert "Error" in err
        # Verbose mode should print traceback
        assert "Traceback" in err or "PodmanServiceUnavailable" in err

    def test_unknown_dispatch_returns_1(self, capsys):
        """If somehow a command/subcommand pair isn't in _DISPATCH, return 1."""
        with (
            patch("sys.argv", ["podium-cli", "play", "list"]),
            patch("cli.main._DISPATCH", {}),
        ):
            result = main()
        assert result == 1

    def test_handler_error_verbose_traceback(self, tmp_path, capsys):
        with (
            patch("sys.argv", ["podium-cli", "play", "list", "-v"]),
            patch.dict("os.environ", {"PODIUM_CONFIG_DIR": str(tmp_path)}),
            patch("core.podium_manager.ContainerEngine") as mock_engine_cls,
        ):
            mock_engine = mock_engine_cls.return_value
            mock_engine.check_podman_available.return_value = True
            mock_engine.check_distrobox_available.return_value = "1.7.0"
            mock_engine.container_exists.return_value = False
            from core.exceptions import PodiumError

            with patch("cli.main._DISPATCH") as mock_dispatch:
                mock_dispatch.get.return_value = MagicMock(side_effect=PodiumError("verbose error"))
                result = main()
        assert result == 1
        err = capsys.readouterr().err
        assert "verbose error" in err
        # Verbose mode should print traceback
        assert "Traceback" in err or "PodiumError" in err


# --- JSON output branches ---


class TestCLIJsonBranches:
    """Cover all remaining --json output branches."""

    def test_play_rename_json(self, mock_mgr, capsys):
        args = make_args(old_name="old", new_name="new", json=True)
        result = cmd_play_rename(mock_mgr, args)
        assert result == 0
        data = json.loads(capsys.readouterr().out)
        assert data["name"] == "renamed"

    def test_play_delete_json(self, mock_mgr, capsys):
        args = make_args(name="dev", yes=True, json=True)
        result = cmd_play_delete(mock_mgr, args)
        assert result == 0
        data = json.loads(capsys.readouterr().out)
        assert data["deleted"] == "dev"

    def test_scene_create_json(self, mock_mgr, capsys):
        args = make_args(name="new", play=None, image=None, json=True)
        result = cmd_scene_create(mock_mgr, args)
        assert result == 0
        data = json.loads(capsys.readouterr().out)
        assert data["name"] == "new-scene"
        assert "id" in data

    def test_scene_stop_json(self, mock_mgr, capsys):
        args = make_args(name="my-scene", json=True)
        cmd_scene_stop(mock_mgr, args)
        output = capsys.readouterr().out
        json_start = output.index("{")
        data = json.loads(output[json_start:])
        assert "state" in data

    def test_scene_delete_aborted(self, mock_mgr, capsys):
        args = make_args(name="my-scene", yes=False, delete_container=False)
        with patch("cli.main.input", return_value="n"):
            result = cmd_scene_delete(mock_mgr, args)
        assert result == 1
        assert "Aborted" in capsys.readouterr().out

    def test_scene_add_app_json(self, mock_mgr, capsys):
        args = make_args(scene="my-scene", name="git", source=None, install_now=False, json=True)
        result = cmd_scene_add_app(mock_mgr, args)
        assert result == 0
        data = json.loads(capsys.readouterr().out)
        assert data["app"] == "git"
        assert data["source"] == "apt"

    def test_scene_remove_app_json(self, mock_mgr, capsys):
        args = make_args(scene="my-scene", name="vim", uninstall_now=False, json=True)
        result = cmd_scene_remove_app(mock_mgr, args)
        assert result == 0
        data = json.loads(capsys.readouterr().out)
        assert data["removed"] == "vim"

    def test_scene_enable_app_json(self, mock_mgr, capsys):
        args = make_args(scene="my-scene", name="vim", json=True)
        result = cmd_scene_enable_app(mock_mgr, args)
        assert result == 0
        data = json.loads(capsys.readouterr().out)
        assert data["autolaunch"] is True

    def test_scene_disable_app_json(self, mock_mgr, capsys):
        args = make_args(scene="my-scene", name="vim", json=True)
        result = cmd_scene_disable_app(mock_mgr, args)
        assert result == 0
        data = json.loads(capsys.readouterr().out)
        assert data["autolaunch"] is False

    def test_scene_dismiss_error_json(self, mock_mgr, capsys):
        args = make_args(name="my-scene", json=True)
        cmd_scene_dismiss_error(mock_mgr, args)
        data = json.loads(capsys.readouterr().out)
        assert data["name"] == "my-scene"

    def test_scene_clone_json(self, mock_mgr, capsys):
        args = make_args(name="my-scene", new_name="my-clone", json=True)
        cmd_scene_clone(mock_mgr, args)
        data = json.loads(capsys.readouterr().out)
        assert data["cloned_from"] == "my-scene"


class TestSceneStatusExtended:
    """Cover scene status with running stats, error_message, env vars."""

    def test_error_message_display(self, mock_mgr, capsys):
        scene = Scene(
            id="s1",
            name="err-scene",
            play_id="p1",
            state=SceneState.ERROR,
            image="ubuntu:24.04",
            error_message="container crashed",
        )
        mock_mgr.scenes.get_scene_by_name.return_value = scene
        args = make_args(name="err-scene")
        cmd_scene_status(mock_mgr, args)
        output = capsys.readouterr().out
        assert "container crashed" in output

    def test_env_vars_display(self, mock_mgr, capsys):
        scene = Scene(
            id="s1",
            name="env-scene",
            play_id="p1",
            state=SceneState.STOPPED,
            image="ubuntu:24.04",
            environment_variables={"FOO": "bar", "BAZ": "qux"},
        )
        mock_mgr.scenes.get_scene_by_name.return_value = scene
        args = make_args(name="env-scene")
        cmd_scene_status(mock_mgr, args)
        output = capsys.readouterr().out
        assert "FOO=bar" in output
        assert "BAZ=qux" in output
        assert "Environment" in output

    def test_running_stats_text(self, mock_mgr, capsys):
        from core.models import ContainerStats

        scene = Scene(
            id="s1",
            name="run-scene",
            play_id="p1",
            state=SceneState.RUNNING,
            image="ubuntu:24.04",
        )
        mock_mgr.scenes.get_scene_by_name.return_value = scene
        mock_mgr.engine.get_container_stats.return_value = ContainerStats(
            cpu_percent=25.5,
            mem_usage_bytes=512 * 1024 * 1024,
            mem_limit_bytes=4 * 1024 * 1024 * 1024,
        )
        args = make_args(name="run-scene")
        cmd_scene_status(mock_mgr, args)
        output = capsys.readouterr().out
        assert "25.5%" in output
        assert "Resources" in output

    def test_running_stats_json(self, mock_mgr, capsys):
        from core.models import ContainerStats

        scene = Scene(
            id="s1",
            name="run-scene",
            play_id="p1",
            state=SceneState.RUNNING,
            image="ubuntu:24.04",
        )
        mock_mgr.scenes.get_scene_by_name.return_value = scene
        mock_mgr.engine.get_container_stats.return_value = ContainerStats(
            cpu_percent=10.0,
            mem_usage_bytes=1024,
            mem_limit_bytes=4096,
        )
        args = make_args(name="run-scene", json=True)
        cmd_scene_status(mock_mgr, args)
        data = json.loads(capsys.readouterr().out)
        assert "stats" in data
        assert data["stats"]["cpu_percent"] == 10.0

    def test_running_stats_error_suppressed(self, mock_mgr, capsys):
        from core.exceptions import PodiumError

        scene = Scene(
            id="s1",
            name="run-scene",
            play_id="p1",
            state=SceneState.RUNNING,
            image="ubuntu:24.04",
        )
        mock_mgr.scenes.get_scene_by_name.return_value = scene
        mock_mgr.engine.get_container_stats.side_effect = PodiumError("no stats")
        args = make_args(name="run-scene")
        result = cmd_scene_status(mock_mgr, args)
        assert result == 0
        # Should still work, just no Resources section
        output = capsys.readouterr().out
        assert "Resources" not in output

    def test_running_stats_json_error_suppressed(self, mock_mgr, capsys):
        from core.exceptions import PodiumError

        scene = Scene(
            id="s1",
            name="run-scene",
            play_id="p1",
            state=SceneState.RUNNING,
            image="ubuntu:24.04",
        )
        mock_mgr.scenes.get_scene_by_name.return_value = scene
        mock_mgr.engine.get_container_stats.side_effect = PodiumError("no stats")
        args = make_args(name="run-scene", json=True)
        cmd_scene_status(mock_mgr, args)
        data = json.loads(capsys.readouterr().out)
        assert "stats" not in data


class TestSceneExecEdgeCases:
    def test_empty_command_after_separator(self, mock_mgr, capsys):
        scene = Scene(id="s1", name="my-scene", state=SceneState.RUNNING)
        mock_mgr.scenes.get_scene_by_name.return_value = scene
        args = make_args(name="my-scene", command=["--"])
        result = cmd_scene_exec(mock_mgr, args)
        assert result == 1
        assert "no command" in capsys.readouterr().err

    def test_completely_empty_command(self, mock_mgr, capsys):
        scene = Scene(id="s1", name="my-scene", state=SceneState.RUNNING)
        mock_mgr.scenes.get_scene_by_name.return_value = scene
        args = make_args(name="my-scene", command=[])
        result = cmd_scene_exec(mock_mgr, args)
        assert result == 1
        assert "no command" in capsys.readouterr().err


class TestCmdVersion:
    def test_text_output(self, capsys):
        from cli.main import cmd_version

        args = make_args()
        result = cmd_version(args)
        assert result == 0
        assert "podium-cli" in capsys.readouterr().out

    def test_json_output(self, capsys):
        from cli.main import cmd_version

        args = make_args(json=True)
        result = cmd_version(args)
        assert result == 0
        data = json.loads(capsys.readouterr().out)
        assert "version" in data
