"""Podium CLI — manage containerized environments from the terminal."""

from __future__ import annotations

import argparse
import json
import os
import sys
from typing import TYPE_CHECKING, Any

from core.exceptions import PodiumError
from core.models import Application, AppSource

if TYPE_CHECKING:
    from core.models import Scene
    from core.podium_manager import PodiumManager


def _print_table(headers: list[str], rows: list[list[str]]) -> None:
    """Print a column-aligned table."""
    if not rows:
        return
    widths = [len(h) for h in headers]
    for row in rows:
        for i, cell in enumerate(row):
            widths[i] = max(widths[i], len(cell))
    header_line = "  ".join(h.ljust(widths[i]) for i, h in enumerate(headers))
    print(header_line)
    print("  ".join("-" * w for w in widths))
    for row in rows:
        print("  ".join(cell.ljust(widths[i]) for i, cell in enumerate(row)))


def _print_json(data: Any) -> None:
    """Print data as formatted JSON."""
    print(json.dumps(data, indent=2))


def _confirm(message: str, yes: bool = False) -> bool:
    """Prompt for confirmation. Returns True if confirmed."""
    if yes:
        return True
    try:
        answer = input(f"{message} [y/N]: ").strip().lower()
    except (EOFError, KeyboardInterrupt):
        print()
        return False
    return answer in ("y", "yes")


def _resolve_play_id(manager: PodiumManager, name: str) -> str:
    """Resolve a play name to its ID."""
    play = manager.plays.get_play(name)
    return play.id


def _find_app(scene: Scene, app_name: str) -> Application | None:
    """Find an application in a scene by name."""
    for app in scene.applications:
        if app.id == app_name:
            return app
    return None


def _format_bytes(n: int | float) -> str:
    """Format bytes into a human-readable string."""
    value = float(n)
    for unit in ("B", "KiB", "MiB", "GiB"):
        if value < 1024:
            return f"{value:.1f} {unit}"
        value /= 1024
    return f"{value:.1f} TiB"


# --- Play commands ---


def cmd_play_list(manager: PodiumManager, args: argparse.Namespace) -> int:
    plays = manager.plays.list_plays()
    scenes = manager.scenes.list_scenes()

    if args.json:
        data = []
        for p in plays:
            count = sum(1 for s in scenes if s.play_id == p.id)
            data.append({"name": p.name, "id": p.id, "scenes": count})
        _print_json(data)
        return 0

    if not plays:
        print("No plays found.")
        return 0

    rows = []
    for p in plays:
        count = sum(1 for s in scenes if s.play_id == p.id)
        rows.append([p.name, str(count), p.id])
    _print_table(["NAME", "SCENES", "ID"], rows)
    return 0


def cmd_play_create(manager: PodiumManager, args: argparse.Namespace) -> int:
    play = manager.create_play(args.name)
    if args.json:
        _print_json(play.to_dict())
    else:
        print(f"Created play '{play.name}'")
    return 0


def cmd_play_rename(manager: PodiumManager, args: argparse.Namespace) -> int:
    play = manager.rename_play(args.old_name, args.new_name)
    if args.json:
        _print_json(play.to_dict())
    else:
        print(f"Renamed play '{args.old_name}' -> '{play.name}'")
    return 0


def cmd_play_delete(manager: PodiumManager, args: argparse.Namespace) -> int:
    if not _confirm(f"Delete play '{args.name}'?", args.yes):
        print("Aborted.")
        return 1
    manager.delete_play(args.name)
    if args.json:
        _print_json({"deleted": args.name})
    else:
        print(f"Deleted play '{args.name}'")
    return 0


def cmd_play_reorder(manager: PodiumManager, args: argparse.Namespace) -> int:
    plays = manager.reorder_plays(args.names)
    if args.json:
        _print_json([p.to_dict() for p in plays])
    else:
        for i, p in enumerate(plays):
            print(f"  {i + 1}. {p.name}")
    return 0


# --- Scene commands ---


def cmd_scene_list(manager: PodiumManager, args: argparse.Namespace) -> int:
    play_id = None
    if args.play:
        play_id = _resolve_play_id(manager, args.play)

    scenes = manager.scenes.list_scenes(play_id=play_id)

    state_filter = getattr(args, "state", None)
    if state_filter:
        scenes = [s for s in scenes if s.state.value == state_filter]

    plays = {p.id: p.name for p in manager.plays.list_plays()}

    if args.json:
        data = []
        for s in scenes:
            data.append(
                {
                    "name": s.name,
                    "id": s.id,
                    "state": s.state.value,
                    "image": s.image,
                    "play": plays.get(s.play_id, ""),
                    "apps": len(s.applications),
                }
            )
        _print_json(data)
        return 0

    if not scenes:
        print("No scenes found.")
        return 0

    rows = []
    for s in scenes:
        play_name = plays.get(s.play_id, "")
        rows.append([s.name, s.state.value, s.image, play_name, str(len(s.applications))])
    _print_table(["NAME", "STATE", "IMAGE", "PLAY", "APPS"], rows)
    return 0


def cmd_scene_create(manager: PodiumManager, args: argparse.Namespace) -> int:
    play_id = ""
    if args.play:
        play_id = _resolve_play_id(manager, args.play)

    image = args.image or "ubuntu:24.04"
    scene = manager.create_scene(args.name, play_id=play_id, image=image)

    if args.json:
        _print_json({"name": scene.name, "id": scene.id, "image": scene.image})
    else:
        print(f"Created scene '{scene.name}' (image: {scene.image})")
    return 0


def cmd_scene_start(manager: PodiumManager, args: argparse.Namespace) -> int:
    scene = manager.scenes.get_scene_by_name(args.name)
    print(f"Starting scene '{scene.name}'...")
    manager.launch_scene(scene.id)
    if args.json:
        _print_json({"name": scene.name, "state": scene.state.value})
    else:
        print(f"Scene '{scene.name}' is now running.")
    return 0


def cmd_scene_stop(manager: PodiumManager, args: argparse.Namespace) -> int:
    scene = manager.scenes.get_scene_by_name(args.name)
    print(f"Stopping scene '{scene.name}'...")
    manager.stop_scene(scene.id)
    if args.json:
        _print_json({"name": scene.name, "state": scene.state.value})
    else:
        print(f"Scene '{scene.name}' stopped.")
    return 0


def cmd_scene_delete(manager: PodiumManager, args: argparse.Namespace) -> int:
    scene = manager.scenes.get_scene_by_name(args.name)
    delete_container = getattr(args, "delete_container", False)
    msg = f"Delete scene '{scene.name}'"
    if delete_container:
        msg += " and its container"
    if not _confirm(f"{msg}?", args.yes):
        print("Aborted.")
        return 1
    manager.delete_scene(scene.id, delete_container=delete_container)
    if args.json:
        _print_json({"deleted": args.name, "container_deleted": delete_container})
    else:
        extra = " (container also deleted)" if delete_container else ""
        print(f"Deleted scene '{args.name}'{extra}")
    return 0


def cmd_scene_clone(manager: PodiumManager, args: argparse.Namespace) -> int:
    scene = manager.scenes.get_scene_by_name(args.name)
    clone = manager.clone_scene(scene.id, args.new_name)
    if args.json:
        _print_json({"name": clone.name, "id": clone.id, "cloned_from": scene.name})
    else:
        print(f"Cloned scene '{scene.name}' -> '{clone.name}'")
    return 0


def cmd_scene_restart(manager: PodiumManager, args: argparse.Namespace) -> int:
    scene = manager.scenes.get_scene_by_name(args.name)
    print(f"Restarting scene '{scene.name}'...")
    manager.restart_scene(scene.id)
    if args.json:
        _print_json({"name": scene.name, "state": scene.state.value})
    else:
        print(f"Scene '{scene.name}' restarted.")
    return 0


def cmd_scene_dismiss_error(manager: PodiumManager, args: argparse.Namespace) -> int:
    scene = manager.scenes.get_scene_by_name(args.name)
    manager.dismiss_error(scene.id)
    if args.json:
        _print_json({"name": scene.name, "state": scene.state.value})
    else:
        print(f"Dismissed error for scene '{scene.name}'")
    return 0


def cmd_scene_status(manager: PodiumManager, args: argparse.Namespace) -> int:
    scene = manager.scenes.get_scene_by_name(args.name)
    plays = {p.id: p.name for p in manager.plays.list_plays()}
    play_name = plays.get(scene.play_id, "")

    if args.json:
        data: dict[str, Any] = {
            "name": scene.name,
            "id": scene.id,
            "state": scene.state.value,
            "image": scene.image,
            "play": play_name,
            "applications": [a.to_dict() for a in scene.applications],
            "environment_variables": dict(scene.environment_variables),
        }
        if scene.state.value == "running":
            try:
                stats = manager.engine.get_container_stats(scene.name)
                data["stats"] = {
                    "cpu_percent": stats.cpu_percent,
                    "mem_usage": stats.mem_usage_bytes,
                    "mem_limit": stats.mem_limit_bytes,
                }
            except PodiumError:
                pass
        _print_json(data)
        return 0

    print(f"Name:   {scene.name}")
    print(f"ID:     {scene.id}")
    print(f"State:  {scene.state.value}")
    print(f"Image:  {scene.image}")
    if play_name:
        print(f"Play:   {play_name}")
    if scene.error_message:
        print(f"Error:  {scene.error_message}")

    if scene.applications:
        print(f"\nApplications ({len(scene.applications)}):")
        for app in scene.applications:
            auto = "auto" if app.autolaunch else "manual"
            print(f"  - {app.id} ({app.source.value}, {auto})")

    if scene.environment_variables:
        print(f"\nEnvironment ({len(scene.environment_variables)}):")
        for key, value in sorted(scene.environment_variables.items()):
            print(f"  {key}={value}")

    if scene.state.value == "running":
        try:
            stats = manager.engine.get_container_stats(scene.name)
            mem_used = _format_bytes(stats.mem_usage_bytes)
            mem_limit = _format_bytes(stats.mem_limit_bytes)
            print("\nResources:")
            print(f"  CPU:    {stats.cpu_percent:.1f}%")
            print(f"  Memory: {mem_used} / {mem_limit}")
        except PodiumError:
            pass

    return 0


def cmd_scene_add_app(manager: PodiumManager, args: argparse.Namespace) -> int:
    scene = manager.scenes.get_scene_by_name(args.scene)
    source = AppSource(args.source) if args.source else AppSource.APT
    install_now = getattr(args, "install_now", False)
    manager.add_application(scene.id, args.name, source=source.value, install_now=install_now)
    if args.json:
        _print_json({"scene": args.scene, "app": args.name, "source": source.value})
    else:
        action = "Added and installed" if install_now else "Added"
        print(f"{action} app '{args.name}' in scene '{args.scene}'")
    return 0


def cmd_scene_remove_app(manager: PodiumManager, args: argparse.Namespace) -> int:
    scene = manager.scenes.get_scene_by_name(args.scene)
    uninstall_now = getattr(args, "uninstall_now", False)
    manager.remove_application(scene.id, args.name, uninstall_now=uninstall_now)
    if args.json:
        _print_json({"scene": args.scene, "removed": args.name})
    else:
        action = "Removed and uninstalled" if uninstall_now else "Removed"
        print(f"{action} app '{args.name}' from scene '{args.scene}'")
    return 0


def cmd_scene_enable_app(manager: PodiumManager, args: argparse.Namespace) -> int:
    scene = manager.scenes.get_scene_by_name(args.scene)
    app = _find_app(scene, args.name)
    if app is None:
        print(f"Error: app '{args.name}' not found in scene '{args.scene}'", file=sys.stderr)
        return 1
    app.autolaunch = True
    manager.update_scene(scene)
    if args.json:
        _print_json({"scene": args.scene, "app": args.name, "autolaunch": True})
    else:
        print(f"Enabled autolaunch for '{args.name}' in scene '{args.scene}'")
    return 0


def cmd_scene_disable_app(manager: PodiumManager, args: argparse.Namespace) -> int:
    scene = manager.scenes.get_scene_by_name(args.scene)
    app = _find_app(scene, args.name)
    if app is None:
        print(f"Error: app '{args.name}' not found in scene '{args.scene}'", file=sys.stderr)
        return 1
    app.autolaunch = False
    manager.update_scene(scene)
    if args.json:
        _print_json({"scene": args.scene, "app": args.name, "autolaunch": False})
    else:
        print(f"Disabled autolaunch for '{args.name}' in scene '{args.scene}'")
    return 0


def cmd_scene_exec(manager: PodiumManager, args: argparse.Namespace) -> int:
    scene = manager.scenes.get_scene_by_name(args.name)
    if scene.state.value != "running":
        print(f"Error: scene '{scene.name}' is not running", file=sys.stderr)
        return 1
    cmd_parts = list(args.command)
    # Strip leading '--' separator if present
    if cmd_parts and cmd_parts[0] == "--":
        cmd_parts = cmd_parts[1:]
    if not cmd_parts:
        print("Error: no command specified", file=sys.stderr)
        return 1
    command = " ".join(cmd_parts)
    exit_code, output = manager.engine.exec_in_distrobox(scene.name, command)
    if args.json:
        _print_json({"scene": scene.name, "exit_code": exit_code, "output": output})
    else:
        if output:
            print(output, end="" if output.endswith("\n") else "\n")
    return exit_code


def cmd_scene_set_env(manager: PodiumManager, args: argparse.Namespace) -> int:
    scene = manager.scenes.get_scene_by_name(args.name)
    scene.environment_variables[args.key] = args.value
    manager.update_scene(scene)
    if args.json:
        _print_json({"scene": scene.name, "key": args.key, "value": args.value})
    else:
        print(f"Set {args.key}={args.value} on scene '{scene.name}'")
    return 0


def cmd_scene_unset_env(manager: PodiumManager, args: argparse.Namespace) -> int:
    scene = manager.scenes.get_scene_by_name(args.name)
    if args.key not in scene.environment_variables:
        print(f"Error: variable '{args.key}' not set on scene '{scene.name}'", file=sys.stderr)
        return 1
    del scene.environment_variables[args.key]
    manager.update_scene(scene)
    if args.json:
        _print_json({"scene": scene.name, "removed": args.key})
    else:
        print(f"Removed '{args.key}' from scene '{scene.name}'")
    return 0


def cmd_version(args: argparse.Namespace) -> int:
    """Show Podium version."""
    version = "0.1.0"
    if args.json:
        _print_json({"version": version})
    else:
        print(f"podium-cli {version}")
    return 0


def cmd_logs(args: argparse.Namespace) -> int:
    """Show the Podium log file."""
    log_path = os.path.join(
        os.environ.get("XDG_CACHE_HOME", os.path.expanduser("~/.cache")),
        "podium",
        "podium.log",
    )
    if not os.path.exists(log_path):
        print("No log file found.", file=sys.stderr)
        return 1

    if args.json:
        _print_json({"log_path": log_path})
        return 0

    lines = getattr(args, "lines", 50)
    with open(log_path) as f:
        all_lines = f.readlines()
    for line in all_lines[-lines:]:
        print(line, end="")
    return 0


def cmd_scene_export(manager: PodiumManager, args: argparse.Namespace) -> int:
    scene = manager.scenes.get_scene_by_name(args.name)
    output = args.output or f"{scene.name}.podium.yml"
    path = manager.export_scene(scene.id, output)
    if args.json:
        _print_json({"exported": scene.name, "path": path})
    else:
        print(f"Exported scene '{scene.name}' to {path}")
    return 0


def cmd_scene_import(manager: PodiumManager, args: argparse.Namespace) -> int:
    play_id = ""
    if args.play:
        play_id = _resolve_play_id(manager, args.play)

    conflict = args.conflict or "cancel"
    scene = manager.import_scene(args.file, play_id=play_id, conflict=conflict)
    if args.json:
        _print_json({"imported": scene.name, "id": scene.id})
    else:
        print(f"Imported scene '{scene.name}' (id: {scene.id})")
    return 0


# --- Parser ---


def _global_options() -> argparse.ArgumentParser:
    """Shared parent parser with global options."""
    parent = argparse.ArgumentParser(add_help=False)
    parent.add_argument("--json", action="store_true", help="Output as JSON")
    verbosity = parent.add_mutually_exclusive_group()
    verbosity.add_argument("-v", "--verbose", action="store_true", help="Enable debug logging")
    verbosity.add_argument("-q", "--quiet", action="store_true", help="Suppress non-error output")
    parent.add_argument(
        "--config-dir",
        metavar="PATH",
        help="Custom config directory (env: PODIUM_CONFIG_DIR)",
    )
    parent.add_argument("--yes", action="store_true", help="Skip confirmation prompts")
    return parent


def build_parser() -> argparse.ArgumentParser:
    global_opts = _global_options()

    parser = argparse.ArgumentParser(
        prog="podium-cli",
        description="Manage Podium containerized environments",
        parents=[global_opts],
    )

    subparsers = parser.add_subparsers(dest="command")

    # --- version ---
    subparsers.add_parser("version", help="Show version information", parents=[global_opts])

    # --- logs ---
    p = subparsers.add_parser("logs", help="Show the Podium log file", parents=[global_opts])
    p.add_argument(
        "-n", "--lines", type=int, default=50, help="Number of lines to show (default: 50)"
    )

    # --- play ---
    play_parser = subparsers.add_parser("play", help="Manage plays", parents=[global_opts])
    play_sub = play_parser.add_subparsers(dest="subcommand")

    play_sub.add_parser("list", help="List all plays", parents=[global_opts])

    p = play_sub.add_parser("create", help="Create a new play", parents=[global_opts])
    p.add_argument("name", help="Play name")

    p = play_sub.add_parser("rename", help="Rename a play", parents=[global_opts])
    p.add_argument("old_name", help="Current name")
    p.add_argument("new_name", help="New name")

    p = play_sub.add_parser("delete", help="Delete a play", parents=[global_opts])
    p.add_argument("name", help="Play name")

    p = play_sub.add_parser("reorder", help="Reorder plays", parents=[global_opts])
    p.add_argument("names", nargs="+", help="Play names in desired order")

    # --- scene ---
    scene_parser = subparsers.add_parser("scene", help="Manage scenes", parents=[global_opts])
    scene_sub = scene_parser.add_subparsers(dest="subcommand")

    p = scene_sub.add_parser("list", help="List all scenes", parents=[global_opts])
    p.add_argument("--play", metavar="NAME", help="Filter by play name")
    p.add_argument(
        "--state",
        choices=["stopped", "starting", "running", "stopping", "updating", "error"],
        help="Filter by state",
    )

    p = scene_sub.add_parser("create", help="Create a new scene", parents=[global_opts])
    p.add_argument("name", help="Scene name")
    p.add_argument("--play", metavar="NAME", help="Assign to a play")
    p.add_argument("--image", metavar="IMAGE", help="Container image (default: ubuntu:24.04)")

    p = scene_sub.add_parser("start", help="Start a scene", parents=[global_opts])
    p.add_argument("name", help="Scene name")

    p = scene_sub.add_parser("stop", help="Stop a scene", parents=[global_opts])
    p.add_argument("name", help="Scene name")

    p = scene_sub.add_parser("delete", help="Delete a scene", parents=[global_opts])
    p.add_argument("name", help="Scene name")
    p.add_argument(
        "--delete-container",
        action="store_true",
        dest="delete_container",
        help="Also delete the Podman container",
    )

    p = scene_sub.add_parser("status", help="Show scene details and stats", parents=[global_opts])
    p.add_argument("name", help="Scene name")

    p = scene_sub.add_parser("add-app", help="Add an application to a scene", parents=[global_opts])
    p.add_argument("scene", help="Scene name")
    p.add_argument("--name", required=True, help="Application name")
    p.add_argument(
        "--source", choices=["apt", "flatpak", "snap", "appimage"], help="Install source"
    )
    p.add_argument(
        "--install-now",
        action="store_true",
        dest="install_now",
        help="Install immediately if scene is running",
    )

    p = scene_sub.add_parser(
        "remove-app", help="Remove an application from a scene", parents=[global_opts]
    )
    p.add_argument("scene", help="Scene name")
    p.add_argument("--name", required=True, help="Application name")
    p.add_argument(
        "--uninstall-now",
        action="store_true",
        dest="uninstall_now",
        help="Uninstall immediately if scene is running",
    )

    p = scene_sub.add_parser(
        "enable-app", help="Enable autolaunch for an app", parents=[global_opts]
    )
    p.add_argument("scene", help="Scene name")
    p.add_argument("--name", required=True, help="Application name")

    p = scene_sub.add_parser(
        "disable-app", help="Disable autolaunch for an app", parents=[global_opts]
    )
    p.add_argument("scene", help="Scene name")
    p.add_argument("--name", required=True, help="Application name")

    p = scene_sub.add_parser(
        "exec",
        help="Execute a command in a running scene (use -- before command)",
        parents=[global_opts],
    )
    p.add_argument("name", help="Scene name")
    p.add_argument("command", nargs=argparse.REMAINDER, help="Command to execute (after --)")

    p = scene_sub.add_parser("set-env", help="Set an environment variable", parents=[global_opts])
    p.add_argument("name", help="Scene name")
    p.add_argument("--key", required=True, help="Variable name")
    p.add_argument("--value", required=True, help="Variable value")

    p = scene_sub.add_parser(
        "unset-env", help="Remove an environment variable", parents=[global_opts]
    )
    p.add_argument("name", help="Scene name")
    p.add_argument("--key", required=True, help="Variable name")

    p = scene_sub.add_parser("clone", help="Clone a scene", parents=[global_opts])
    p.add_argument("name", help="Source scene name")
    p.add_argument("new_name", help="Name for the clone")

    p = scene_sub.add_parser("restart", help="Restart a running scene", parents=[global_opts])
    p.add_argument("name", help="Scene name")

    p = scene_sub.add_parser(
        "dismiss-error", help="Dismiss error state for a scene", parents=[global_opts]
    )
    p.add_argument("name", help="Scene name")

    p = scene_sub.add_parser("export", help="Export a scene to a YAML file", parents=[global_opts])
    p.add_argument("name", help="Scene name")
    p.add_argument("--output", metavar="FILE", help="Output file path (default: <name>.podium.yml)")

    p = scene_sub.add_parser(
        "import", help="Import a scene from a YAML file", parents=[global_opts]
    )
    p.add_argument("file", help="Path to .podium.yml file")
    p.add_argument("--play", metavar="NAME", help="Assign to a play")
    p.add_argument(
        "--conflict",
        choices=["cancel", "overwrite", "rename"],
        help="How to handle name collisions (default: cancel)",
    )

    return parser


# --- Dispatch ---

_DISPATCH = {
    ("play", "list"): cmd_play_list,
    ("play", "create"): cmd_play_create,
    ("play", "rename"): cmd_play_rename,
    ("play", "delete"): cmd_play_delete,
    ("play", "reorder"): cmd_play_reorder,
    ("scene", "list"): cmd_scene_list,
    ("scene", "create"): cmd_scene_create,
    ("scene", "start"): cmd_scene_start,
    ("scene", "stop"): cmd_scene_stop,
    ("scene", "restart"): cmd_scene_restart,
    ("scene", "delete"): cmd_scene_delete,
    ("scene", "clone"): cmd_scene_clone,
    ("scene", "status"): cmd_scene_status,
    ("scene", "dismiss-error"): cmd_scene_dismiss_error,
    ("scene", "exec"): cmd_scene_exec,
    ("scene", "set-env"): cmd_scene_set_env,
    ("scene", "unset-env"): cmd_scene_unset_env,
    ("scene", "add-app"): cmd_scene_add_app,
    ("scene", "remove-app"): cmd_scene_remove_app,
    ("scene", "enable-app"): cmd_scene_enable_app,
    ("scene", "disable-app"): cmd_scene_disable_app,
    ("scene", "export"): cmd_scene_export,
    ("scene", "import"): cmd_scene_import,
}


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        return 1

    # Handle top-level commands that don't need a manager
    if args.command == "version":
        return cmd_version(args)
    if args.command == "logs":
        return cmd_logs(args)

    if not getattr(args, "subcommand", None):
        # Print help for the subcommand group
        parser.parse_args([args.command, "--help"])
        return 1

    handler = _DISPATCH.get((args.command, args.subcommand))
    if handler is None:
        parser.print_help()
        return 1

    config_dir = args.config_dir or os.environ.get("PODIUM_CONFIG_DIR")

    from core.podium_manager import PodiumManager

    manager = PodiumManager(config_dir=config_dir, debug=args.verbose, quiet=args.quiet)

    try:
        manager.startup()
    except PodiumError as e:
        print(f"Error: {e}", file=sys.stderr)
        if args.verbose:
            import traceback

            traceback.print_exc()
        return 1

    try:
        return handler(manager, args)
    except PodiumError as e:
        if args.json:
            _print_json({"error": str(e)})
        else:
            print(f"Error: {e}", file=sys.stderr)
        if args.verbose:
            import traceback

            traceback.print_exc()
        return 1
