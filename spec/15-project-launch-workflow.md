# `spec/15-project-launch-workflow.md`

## Scene Launch Workflow

### 1. Overview

This document provides a textual, step-by-step description of the workflow for launching a **Scene**. This workflow is the core feature of Podium, orchestrating the container, the GNOME desktop environment, and the individual applications into a unified, ready-to-use workspace.

The process begins when a user triggers a "launch" action (from the Dashboard, the Top Bar Menu, or the Quick Switcher) for a Scene that is in the `STOPPED` state. The workflow is orchestrated by the `SceneManager` in the Core Logic Library.

### 2. Workflow Sequence

1.  **User Action:**
    *   The user clicks the "Launch" button for a `STOPPED` Scene (e.g., "My Web Dev Scene").

2.  **Initial State Transition:**
    *   The `SceneManager` immediately transitions the Scene's state from `STOPPED` to `STARTING`.
    *   An event is emitted to the UI (Dashboard and GNOME Extension), which updates to show the `STARTING` status (e.g., a yellow, pulsing indicator).

3.  **Check for Pending Changes:**
    *   The `SceneManager` checks if the Scene has any pending configuration changes (i.e., if its last state was `UPDATING`).
    *   **If Yes (Pending Changes):** The `ContainerEngine` is instructed to execute `distrobox-assemble create --file <path_to_scene.ini> --replace`. This is a long-running operation that recreates the container to apply the changes.
    *   **If No (No Pending Changes):** The workflow proceeds to the next step.

4.  **Container Verification & Start:**
    *   The `SceneManager` invokes the `ContainerEngine`.
    *   **Action 4.1: Check if container exists:** The `ContainerEngine` checks via the Podman API if a container for this Scene already exists.
        *   If it does not exist, the `ContainerEngine` runs `distrobox-assemble create` to build it for the first time.
    *   **Action 4.2: Start the container:** The `ContainerEngine` uses the Podman API (`POST /containers/{id}/start`) to ensure the container is running. If it's already running, the API call succeeds without action.

5.  **Workspace Preparation (D-Bus Communication):**
    *   The `SceneManager` invokes the `DbusService`.
    *   The `DbusService` sends a request to the GNOME Shell Extension via a D-Bus method (e.g., `PrepareWorkspace(scene_config)`).
    *   The GNOME Extension receives this request and performs the following actions:
        *   **Action 5.1: Name the Workspace:** It renames the target workspace to match the Scene's name (e.g., "Workspace 2: My Web Dev Scene").
        *   **Action 5.2: Switch to Workspace:** It programmatically activates the target workspace, bringing it into view for the user.
    *   Once the workspace is active, the extension sends a confirmation signal back to the Main Application.

6.  **Application Launch Sequence:**
    *   Upon receiving confirmation from the extension, the `SceneManager` begins launching the applications for the Scene.
    *   It retrieves the list of applications from the Scene's `metadata.json` file and filters for only those with `autolaunch: true`.
    *   For each application in the filtered list:
        *   The `ContainerEngine` is instructed to launch the application.
        *   The `ContainerEngine` uses `distrobox` to find the correct `.desktop` file for the exported application.
        *   It executes the launch command for the application (e.g., `gtk-launch MyWebDevScene-firefox`).
    *   **Implementation Note:** The application launches are initiated sequentially with a small delay (e.g., 100-200ms) between each to avoid overwhelming the system and to ensure windows appear in a somewhat predictable order.

7.  **Final State Transition and UI Update:**
    *   After initiating the launch for all auto-launch applications, the `SceneManager` considers the launch sequence complete.
    *   It transitions the Scene's state from `STARTING` to **`RUNNING`**.
    *   An event is emitted to the UI (Dashboard and GNOME Extension), which updates the status indicator to green. The Top Bar Indicator now shows "My Web Dev Scene" as the active Scene.

### 3. Error Handling

*   **Container Start Failure:**
    *   If any of the `distrobox-assemble` or Podman API calls fail in step 3 or 4, the entire workflow is aborted.
    *   The Scene's state is immediately transitioned to `ERROR`.
    *   The captured error message is stored, and an event is sent to the UI to display a "loud" error dialog.

*   **D-Bus/Extension Failure:**
    *   If the Main Application cannot communicate with the GNOME Shell Extension in step 5 (e.g., the extension is disabled or has crashed), the launch workflow is aborted.
    *   The Scene's state is transitioned to `ERROR`.
    *   An error dialog is displayed, explaining that the "Podium GNOME Extension is not available" and guiding the user on how to enable it.

*   **Application Launch Failure:**
    *   If an individual application fails to launch in step 6 (e.g., `gtk-launch` fails), this is considered a non-critical error.
    *   The failure is logged, and a non-blocking toast notification may be shown in the dashboard ("Could not launch Firefox").
    *   The launch sequence continues with the next application. The Scene's overall state still transitions to `RUNNING`, as the environment itself is active.