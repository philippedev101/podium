# `spec/13-application-installation-workflow.md`

## Application Installation Workflow

### 1. Overview

This document provides a textual, step-by-step description of the workflow for installing a new application into an existing **Scene**. This workflow is triggered when a user adds an application to a Scene via the "App Store" in the Scene Configuration Screen.

The process is designed to be dynamic, allowing applications to be added to a Scene "on-the-fly" even while it is running. The installation is handled by the `SceneManager` and `ContainerEngine` in the Core Logic Library.

### 2. Workflow Sequence

1.  **User Action:**
    *   The user is in the "Edit Scene" configuration screen. In the "Applications" tab, they select a new application from the "App Store" (e.g., they check the box for "GIMP").
    *   The user clicks the "Save" button.

2.  **Configuration Update:**
    *   The Main Application's UI calls the `add_app_to_scene(scene_id, app_config)` method in the `SceneManager`.
    *   The `StateManager` is invoked to update the Scene's configuration files:
        *   **Action 2.1: Update `metadata.json`:** The new application (e.g., "GIMP") is added to the `applications` array in the metadata file, with its source (`apt`, `flatpak`, etc.) and a default `autolaunch` status (typically `true` for newly added GUI apps).
        *   **Action 2.2: Update `distrobox.ini`:** The package name for the new application (e.g., `gimp`) is added to the `additional_packages` key in the `.ini` file.

3.  **Check Scene State:**
    *   The `SceneManager` checks the current state of the Scene. The workflow branches based on whether the Scene is `RUNNING` or `STOPPED`.

#### 3.A. Workflow Branch: Scene is `STOPPED`

4.  **Mark for Update:**
    *   The installation is now complete from a configuration perspective. The application package will be installed the next time the container is created or updated.
    *   The UI shows the new application in the list, perhaps with a small note indicating it will be installed on the next launch. The workflow ends here for a stopped Scene.

#### 3.B. Workflow Branch: Scene is `RUNNING` (On-the-Fly Installation)

4.  **Display Feedback:**
    *   The UI immediately shows the new application in the list for that Scene, but with a `STARTING` or "Installing..." status indicator next to it.

5.  **Determine Installation Source:**
    *   The `SceneManager` consults the "App Store" manifest to determine the installation source (`apt`, `flatpak`, `snap`, `appimage`) for the selected application and the container's OS.

6.  **Construct Installation Command:**
    *   A non-interactive installation command is constructed.
    *   **Example (`apt`):** `sudo apt-get update && sudo apt-get install -y gimp`
    *   **Example (`flatpak`):** `flatpak install -y flathub org.gimp.GIMP`

7.  **Execute Installation in Container:**
    *   The `SceneManager` invokes the `ContainerEngine`.
    *   The `ContainerEngine` executes the installation command inside the running container using the `distrobox-enter` interface.
    *   The application captures the standard output and standard error streams in real-time to provide progress feedback to the user (e.g., in a log viewer).

8.  **Handle Installation Result:**
    *   **On Success:** The command returns a zero exit code. The workflow proceeds to step 9.
    *   **On Failure:** The command returns a non-zero exit code. The workflow jumps to step 11 (Error Handling).

9.  **Export Application Launcher:**
    *   The `ContainerEngine` executes the `distrobox-export` command inside the running container for the newly installed application (e.g., `distrobox-enter MyScene -- distrobox-export --app gimp`).

10. **Final State Update (Success):**
    *   The `SceneManager` updates the application's status in its internal state to `INSTALLED` and `STOPPED` (since the app has been installed but is not yet running).
    *   An event is emitted to the UI, which updates the application's status in the list, removing the "Installing..." indicator. The user can now launch this individual app from the Top Bar Menu.
    *   The Scene's overall state is transitioned to `UPDATING` to indicate that the running container has "drifted" from its `.ini` definition and will be recreated on the next full restart.

11. **Final State Update (Failure):**
    *   The `SceneManager` logs the error captured from the installation command.
    *   The `StateManager` is invoked to **revert the changes** made to the `distrobox.ini` and `metadata.json` files, ensuring the configuration remains consistent.
    *   An event is emitted to the UI, which shows a "loud" error dialog explaining that the installation failed and displaying the captured error log. The failed application is removed from the UI list.

### 4. Special Case: AppImage Installation

*   Installing an AppImage requires a different workflow, as it's not a package manager installation.
*   **Workflow:**
    1.  Download the `.AppImage` file using a command like `curl` or `wget` inside the container.
    2.  Make the file executable (`chmod +x myapp.AppImage`).
    3.  Create a custom `.desktop` file for it inside the container (e.g., in `/usr/share/applications/`).
    4.  Run `distrobox-export` on the newly created `.desktop` file.