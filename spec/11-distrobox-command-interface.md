# `spec/11-distrobox-command-interface.md`

## Distrobox Command Interface Specification

### 1. Overview

This document specifies how the **Podium** application interfaces with the `distrobox` command-line tool. While most direct container management is handled via the Podman REST API, Podium must use the `distrobox` executable for high-level operations that are unique to the Distrobox environment.

The `ContainerEngine` class within the Core Logic Library is responsible for encapsulating all `distrobox` command executions. All commands will be run as standard subprocesses, and the application must be designed to parse their text-based output and handle their exit codes.

### 2. General Principles

*   **Command Execution:** All `distrobox` commands will be executed as non-interactive subprocesses using a standard library like Python's `subprocess` module.
*   **Error Handling:** The application must check the exit code of every `distrobox` command. A non-zero exit code signifies an error, and the contents of the command's standard error stream must be captured and logged.
*   **Output Parsing:** The application must be prepared to parse the standard output of `distrobox` commands to confirm success or extract information. Commands should be run with flags that produce machine-readable or easily parsable output where possible (e.g., `--yes` for non-interactive confirmation).

### 3. Required Interactions and Commands

The `ContainerEngine` class must implement methods that map to the following responsibilities, using the specified `distrobox` commands.

#### 3.1. Container Creation and Definition

*   **Responsibility:** To create one or more containers based on a configuration file.
    *   **Method:** `create_containers_from_config(config_path)`
    *   **Command:** `distrobox-assemble create --file <config_path> --replace`
    *   **Usage:** This is the primary method for creating and updating the containers for Scenes. The `--replace` flag is crucial, as it ensures that any changes made to the `distrobox.ini` file are applied by recreating the container. This command is called when a new Scene is created or when applying pending changes to an existing Scene.

#### 3.2. Executing Commands Inside a Container

*   **Responsibility:** To run a command within the context of a specific Distrobox container.
    *   **Method:** `exec_in_distrobox(container_name, command)`
    *   **Command:** `distrobox-enter <container_name> -- <command>`
    *   **Usage:** This is a critical workflow for managing applications inside a container. It will be used for:
        1.  **Installing applications:** e.g., `distrobox-enter MyScene -- sudo apt install -y firefox`
        2.  **Uninstalling applications:** e.g., `distrobox-enter MyScene -- sudo apt remove -y firefox`
        3.  **Exporting application launchers:** e.g., `distrobox-enter MyScene -- distrobox-export --app firefox`
    *   **Implementation Note:** The `--` separator is mandatory to clearly distinguish the command to be executed from the arguments to `distrobox-enter`.

#### 3.3. Application Launcher Management

*   **Responsibility:** To create a `.desktop` launcher on the host for a GUI application installed inside a container.
    *   **Method:** `export_application(container_name, app_name)`
    *   **Command:** `distrobox-enter <container_name> -- distrobox-export --app <app_name>`
    *   **Usage:** This is called immediately after a new GUI application is successfully installed in a Scene's container. The application must confirm the creation of the corresponding `.desktop` file in `~/.local/share/applications/`.

*   **Responsibility:** To remove a `.desktop` launcher from the host.
    *   **Method:** `unexport_application(container_name, app_name)`
    *   **Command:** `distrobox-enter <container_name> -- distrobox-export --app <app_name> --delete`
    *   **Usage:** This is called when an application is removed from a Scene, ensuring that obsolete launchers are cleaned up from the user's system.

#### 3.4. Version and Compatibility Check

*   **Responsibility:** To check the installed version of Distrobox.
    *   **Method:** `get_distrobox_version()`
    *   **Command:** `distrobox --version`
    *   **Usage:** This command should be run on application startup. The application will parse the version string and check it against a known minimum compatible version. If the installed version is too old, the application will display a "fail loudly" error dialog guiding the user to update Distrobox.

### 4. Boundary of Responsibilities

It is important to define what `distrobox` is used for versus what the Podman API is used for.

*   **Use `distrobox` for:**
    *   High-level, opinionated tasks that are specific to the Distrobox environment.
    *   Creating containers from a configuration file (`distrobox-assemble`).
    *   Managing the integration layer between the container and the host (`distrobox-export`).

*   **Use the Podman API for:**
    *   Low-level, direct container lifecycle management.
    *   Starting, stopping, and deleting containers.
    *   Monitoring container status and resource usage.

This separation ensures that Podium leverages the unique strengths of the Distrobox tool for integration while relying on a stable, structured API for general container orchestration.