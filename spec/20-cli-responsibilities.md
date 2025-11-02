# `spec/20-cli-responsibilities.md`

## CLI (Command-Line Interface) Responsibilities

### 1. Overview

This document lists the responsibilities of the **Podium Command-Line Interface (CLI)**. The CLI is a critical component for power users, automation, and scripting. It must be a first-class citizen of the application, not an afterthought.

The CLI will be implemented as a thin wrapper around the same **Core Logic Library** that the main GTK application uses. This ensures 100% feature parity and consistent behavior between the GUI and the CLI. The CLI's primary responsibilities are to parse user commands, call the appropriate methods in the core library, and format the results for display in a terminal.

### 2. Command Structure

The CLI will adopt a standard, hierarchical command structure using `git`-style sub-commands. The main executable will be `podium`.

**Example Structure:**
```
podium <noun> <verb> [arguments] [options]

podium play list
podium scene start MyWebApp
podium scene add-app MyWebApp --name gimp
```

### 3. Required `play` Commands

The `play` subcommand is responsible for managing the top-level organizational units.

*   **`podium play list`**
    *   **Responsibility:** To list all configured Plays.
    *   **Output:** A formatted table with columns for `Name` and `Number of Scenes`.

*   **`podium play create <name>`**
    *   **Responsibility:** To create a new, empty Play.

*   **`podium play rename <old_name> <new_name>`**
    *   **Responsibility:** To rename an existing Play.

*   **`podium play delete <name>`**
    *   **Responsibility:** To delete a Play. It should prompt the user for confirmation.

### 4. Required `scene` Commands

The `scene` subcommand is responsible for all lifecycle and configuration management of a Scene.

*   **`podium scene list [--play <play_name>]`**
    *   **Responsibility:** To list all Scenes. If the `--play` option is provided, it lists only the Scenes within that Play.
    *   **Output:** A formatted table with columns for `Scene Name`, `Play Name`, and `Status` (`Stopped`, `Running`, etc.).

*   **`podium scene create <name>`**
    *   **Responsibility:** To create a new Scene with a default configuration. It will prompt interactively for essential information like the base image if not provided as options.

*   **`podium scene start <name>`**
    *   **Responsibility:** To initiate the "Launch Scene" workflow for a `STOPPED` Scene. The command should stream logs or show a progress bar during the startup process and exit when the Scene is `RUNNING`.

*   **`podium scene stop <name>`**
    *   **Responsibility:** To initiate the "Stop Scene" workflow for a `RUNNING` Scene.

*   **`podium scene delete <name>`**
    *   **Responsibility:** To delete a Scene. It must interactively ask the user whether to also delete the associated container from Podman.

*   **`podium scene status <name>`**
    *   **Responsibility:** To display detailed status information for a specific Scene, including its runtime state, resource usage, and list of running applications.

*   **`podium scene add-app <scene_name> --name <app_name> [--source <source>]`**
    *   **Responsibility:** To add a new application to a Scene's configuration. This will trigger the application installation workflow.

*   **`podium scene remove-app <scene_name> --name <app_name>`**
    *   **Responsibility:** To remove an application from a Scene's configuration.

*   **`podium scene enable-app <scene_name> --name <app_name>`**
    *   **Responsibility:** To set an application's `autolaunch` status to `true`.

*   **`podium scene disable-app <scene_name> --name <app_name>`**
    *   **Responsibility:** To set an application's `autolaunch` status to `false`.

### 5. General Responsibilities and Behavior

*   **Headless Operation:**
    *   **Responsibility:** The CLI must function correctly even if the main Podium GUI application is not running. It achieves this by directly using the Core Logic Library.

*   **Output Formatting:**
    *   **Responsibility:** To provide clear, human-readable output by default (e.g., formatted tables).
    *   It must also provide a **`--json`** global option that will cause all commands to output their results in a machine-readable JSON format, suitable for scripting and integration with other tools.

*   **Interactivity:**
    *   **Responsibility:** To protect the user from destructive actions.
    *   Commands that perform destructive operations (like `delete`) must either prompt for interactive confirmation (`Are you sure? [y/N]`) or require a `--force` or `--yes` flag to be executed non-interactively.

*   **Configuration Location:**
    *   **Responsibility:** To find the application's configuration files.
    *   It must support an environment variable (e.g., `PODIUM_CONFIG_DIR`) or a command-line flag (e.g., `--config-dir`) to allow users to specify a custom location for the configuration directory. If not provided, it will default to `~/.config/podium/`.

*   **Error Handling:**
    *   **Responsibility:** To communicate errors clearly.
    *   If a command fails, the CLI must exit with a non-zero status code.
    *   It must print a clear, concise error message to the standard error stream. For verbose debugging, a `-v` or `--verbose` flag should be available to print full stack traces and logs.