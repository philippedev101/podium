# `spec/14-project-creation-workflow.md`

## Scene Creation Workflow

### 1. Overview

This document provides a textual, step-by-step description of the workflow for creating a new **Scene**. This workflow begins when the user clicks the "Save" button in the "New Scene" configuration screen and ends when the new Scene appears in the main dashboard in the `STOPPED` state, ready for its first launch.

The entire process is orchestrated by the `SceneManager` in the Core Logic Library.

### 2. Workflow Sequence

1.  **User Action:**
    *   The user fills out the necessary information in the "New Scene" configuration screen (at a minimum, the Scene name) and clicks the "Save" button.

2.  **UI Validation:**
    *   The Main Application's UI performs initial validation to ensure mandatory fields are filled (i.e., the Scene name is not empty and does not conflict with an existing Scene name).
    *   If validation fails, an error is displayed to the user, and the workflow stops.

3.  **Core Logic Invocation:**
    *   The UI calls the `create_scene(configuration_data)` method in the `SceneManager` of the Core Logic Library, passing all the user-defined settings as a structured object.

4.  **Configuration File Generation:**
    *   The `StateManager` is invoked to create the two required configuration files on the filesystem.
    *   **Action 4.1: Create `metadata.json`:**
        *   A new `metadata.json` file is created (e.g., `~/.config/podium/metadata/MyNewScene.json`).
        *   The file is populated with all Podium-specific metadata from the `configuration_data`, including the Scene's ID, name, icon, application list (with `autolaunch` status), environment variables, and workspace settings.
    *   **Action 4.2: Create `distrobox.ini`:**
        *   A new `distrobox.ini` file is created (e.g., `~/.config/podium/scenes/MyNewScene.ini`).
        *   The file is populated with the container-specific settings from the `configuration_data`, such as the base `image`, the list of `additional_packages` to be installed, and any `init_hooks` or `volumes`.

5.  **Container Pre-Creation (Assemble):**
    *   The `SceneManager` invokes the `ContainerEngine`.
    *   The `ContainerEngine` executes the `distrobox-assemble create --file <path_to_MyNewScene.ini>` command.
    *   **Behavior:** This command triggers `distrobox` to create the underlying Podman container. This may be a long-running operation if the base image needs to be downloaded.
    *   The application UI transitions the new Scene into a `CREATING` state, providing visual feedback to the user (e.g., a spinner or progress bar).

6.  **Handling Creation Result:**
    *   **On Success:**
        *   The `distrobox-assemble` command returns a zero exit code.
        *   The `SceneManager` is notified of the success.
    *   **On Failure:**
        *   The `distrobox-assemble` command returns a non-zero exit code.
        *   The `ContainerEngine` captures the standard error output.
        *   The `SceneManager` is notified of the failure.

7.  **Final State Transition and UI Update:**
    *   **On Success:**
        *   The `SceneManager` transitions the new Scene's state to **`STOPPED`**.
        *   An event is emitted to the UI, which adds the new Scene to the sidebar list, showing it as ready to be launched.
    *   **On Failure:**
        *   The `SceneManager` transitions the new Scene's state to **`ERROR`**.
        *   An event is emitted to the UI, which adds the new Scene to the sidebar but displays it with a prominent error icon.
        *   The captured error message from the `distrobox-assemble` command is stored and made available to the user.
        *   The incomplete configuration files (`.ini`, `.json`) are **not** deleted, allowing the user to edit the Scene's settings and attempt to fix the error (e.g., by correcting a typo in an image name) and re-trigger the creation process.

### 3. Error Handling

*   **File Permissions:** If the application fails to write the configuration files due to filesystem permissions, the workflow fails immediately at step 4, and a "Permission Denied" error dialog is shown.
*   **Container Creation Failure:** If `distrobox-assemble` fails (e.g., invalid image name, network error, package not found), the Scene is created in an `ERROR` state, and the user is presented with the specific error from Distrobox to help them debug the issue. The user can then edit the Scene's configuration and try again.