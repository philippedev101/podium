# `spec/05-project-lifecycle-states.md`

## Scene Lifecycle States

### 1. Overview

This document provides a textual description of the lifecycle state machine for a **Scene**. A Scene is the core launchable unit in Podium, and it can exist in several distinct states. The Podium application is responsible for managing these states and transitioning between them based on user actions or system events. The current state of a Scene will be visually represented in the UI (e.g., via a colored status dot or text label) and reported to the GNOME Extension via D-Bus.

### 2. Defined States

A Scene can be in one of the following mutually exclusive states at any given time:

*   **`STOPPED`**
    *   **Description:** This is the default, idle state. The Scene's container is not running, and none of its associated applications are active. The Scene is ready to be launched.
    *   **UI Representation:** A grey or empty status indicator.
    *   **Transitions From:** `RUNNING` (via user action "Stop"), `ERROR` (after user acknowledges the error), `STARTING` (if canceled).

*   **`STARTING`**
    *   **Description:** A transitional state that begins when the user initiates a "Launch Scene" action. During this state, the application is performing all the necessary setup tasks.
    *   **Tasks in this state include:**
        1.  Verifying the container exists or creating it via `distrobox-assemble`.
        2.  Ensuring the container is running via the Podman API.
        3.  Communicating with the GNOME Extension to prepare and switch to the target workspace.
        4.  Launching the individual auto-launch applications for the Scene.
    *   **UI Representation:** A yellow or pulsing status indicator, often with a text label like "Starting...". The UI may show a progress bar for long operations like image downloads.
    *   **Transitions From:** `STOPPED` (via user action "Launch Scene").

*   **`RUNNING`**
    *   **Description:** The Scene is fully active. Its container is running, and its auto-launch applications have been successfully started. The user is actively working in this Scene.
    *   **UI Representation:** A green status indicator.
    *   **Transitions From:** `STARTING` (on successful completion of all launch tasks).

*   **`STOPPING`**
    *   **Description:** A transitional state that begins when the user initiates a "Stop Scene" action. The application is in the process of shutting down all applications and the container associated with the Scene.
    *   **Tasks in this state include:**
        1.  Gracefully closing the application windows.
        2.  Stopping the container via the Podman API.
    *   **UI Representation:** A yellow or pulsing status indicator, often with a text label like "Stopping...".
    *   **Transitions From:** `RUNNING` (via user action "Stop").

*   **`UPDATING`**
    *   **Description:** A special state indicating that the user has made changes to the Scene's core configuration (e.g., added a new application, changed the base OS image) while it was running. These changes have been saved but will not take effect until the Scene is stopped and restarted.
    *   **UI Representation:** The Scene remains in the `RUNNING` state, but a distinct warning icon (e.g., a refresh or sync icon) appears next to its status indicator, with a tooltip that says "Changes will be applied on next restart."
    *   **Transitions From:** `RUNNING` (when the user saves a configuration change to a running Scene). The Scene transitions back to a clean `RUNNING` state after a stop/start cycle.

*   **`ERROR`**
    *   **Description:** This state indicates that a critical, unrecoverable error occurred during a state transition, most commonly during the `STARTING` phase.
    *   **Examples of errors:**
        *   The Podman service is not running.
        *   The specified container image cannot be downloaded.
        *   A package installation fails.
        *   The D-Bus connection to the extension fails.
    *   **UI Representation:** A red status indicator with a text label like "Error." The UI should provide a way for the user to view the detailed error message.
    *   **Transitions From:** Any state where a critical failure can occur (primarily `STARTING` and `STOPPING`).

### 3. State Transition Logic (Textual Description)

*   **From `STOPPED` to `STARTING`:**
    *   **Trigger:** User clicks the "Launch" button for the Scene.
    *   **Action:** The application immediately transitions the Scene's state to `STARTING` and begins the launch workflow.

*   **From `STARTING` to `RUNNING`:**
    *   **Trigger:** The launch workflow completes successfully (container is running, workspace is active, all apps are launched).
    *   **Action:** The application transitions the state to `RUNNING`.

*   **From `STARTING` to `ERROR`:**
    *   **Trigger:** An unrecoverable error occurs during the launch workflow.
    *   **Action:** The application aborts the launch, transitions the state to `ERROR`, and stores the error message for the user to view.

*   **From `RUNNING` to `STOPPING`:**
    *   **Trigger:** User clicks the "Stop" button for the Scene.
    *   **Action:** The application transitions the state to `STOPPING` and begins the shutdown workflow.

*   **From `STOPPING` to `STOPPED`:**
    *   **Trigger:** The shutdown workflow completes successfully.
    *   **Action:** The application transitions the state to `STOPPED`.

*   **From `STOPPING` to `ERROR`:**
    *   **Trigger:** An error occurs during the shutdown process (e.g., the container cannot be stopped).
    *   **Action:** The application transitions the state to `ERROR`.

*   **From `RUNNING` to `UPDATING`:**
    *   **Trigger:** While a Scene is in the `RUNNING` state, the user saves a change to its core configuration in the settings screen.
    *   **Action:** The application marks the Scene as having pending changes, which is visually represented as the `UPDATING` status in the UI. The Scene functionally remains `RUNNING`.

*   **From `UPDATING` to `STOPPING`:**
    *   **Trigger:** User clicks "Stop" on a Scene that has pending changes.
    *   **Action:** The Scene transitions to `STOPPING`. Upon the next start, the `STARTING` state will include the recreation/update of the container to apply the pending changes.

*   **From `ERROR` to `STOPPED`:**
    *   **Trigger:** The user acknowledges the error in the UI (e.g., by clicking an "OK" or "Dismiss" button on the error message).
    *   **Action:** The application clears the error and transitions the Scene's state back to `STOPPED`, allowing the user to attempt another launch.