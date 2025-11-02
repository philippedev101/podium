# `spec/03-dbus-api-responsibilities.md`

## D-Bus API Responsibilities

### 1. Overview

This document describes the responsibilities of the D-Bus API provided by the **Podium** Main Application. This API is the formal contract that defines how the GNOME Shell Extension communicates with the main application's core logic. It is a server-side interface, where the Main Application is the "server" and the GNOME Shell Extension is the "client."

The D-Bus service will be registered under a well-known name (e.g., `io.github.yourname.Podium`) at a specific object path (e.g., `/io/github/yourname/Podium`). The API consists of three parts: **Methods**, **Signals**, and **Properties**.

### 2. D-Bus Methods

Methods are functions that the GNOME Shell Extension can call on the Main Application to request data or trigger an action. All methods must be called asynchronously by the extension to avoid blocking the GNOME Shell.

**Data Querying Methods:**

*   **`GetPlays()`**
    *   **Responsibility:** To provide a list of all configured Plays.
    *   **Returns:** An array of structures, where each structure contains the Play's unique ID and its display name. This is used by the extension to build its top-level menus.

*   **`GetScenesForPlay(play_id)`**
    *   **Responsibility:** To provide a list of all Scenes associated with a specific Play.
    *   **Returns:** An array of structures, where each structure contains the Scene's unique ID, display name, and its current status (e.g., `Stopped`, `Running`). This is used to populate submenus in the extension.

*   **`GetActiveScene()`**
    *   **Responsibility:** To provide the ID and name of the currently active Scene. This is used by the extension on startup to set its initial state in the top bar.
    *   **Returns:** A structure containing the active Scene's ID and name, or a null/empty value if no scene is active.

*   **`GetSceneStatus(scene_id)`**
    *   **Responsibility:** To get the detailed status of a single Scene.
    *   **Returns:** A structure containing the Scene's status (`Running`, `Stopped`, etc.), its pinned workspace, and other relevant state information needed by the extension's UI.

**Action-Triggering Methods:**

*   **`LaunchScene(scene_id)`**
    *   **Responsibility:** To initiate the entire workflow for starting a Scene. The Main Application will handle the container creation/start, workspace naming, and subsequent application launches.
    *   **Returns:** An immediate boolean `true` if the launch sequence was successfully initiated, or `false` if there was an immediate error (e.g., Scene not found). The actual progress is reported via signals.

*   **`StopScene(scene_id)`**
    *   **Responsibility:** To initiate the workflow for stopping all applications and the container associated with a Scene.
    *   **Returns:** An immediate boolean `true` if the stop sequence was successfully initiated.

*   **`SwitchToScene(scene_id)`**
    *   **Responsibility:** To request that the GNOME desktop switches to the workspace where a specified Scene is already running. This is a key part of the "Smart Launching" feature.

### 3. D-Bus Signals

Signals are broadcast messages that the Main Application sends out to all connected clients (like the GNOME Shell Extension) to notify them of a change in state. This event-driven approach is highly efficient and ensures the desktop UI is always in sync with the backend.

**Key Signals:**

*   **`PlaysChanged()`**
    *   **Responsibility:** To notify the extension that the list of Plays has changed (a Play was added, removed, or renamed). The extension should respond by calling `GetPlays()` again to refresh its entire menu structure.

*   **`ScenesChanged(play_id)`**
    *   **Responsibility:** To notify the extension that the list of Scenes within a specific Play has changed. The extension should respond by calling `GetScenesForPlay()` for that Play to refresh its submenu.

*   **`SceneStatusChanged(scene_id, new_status, status_message)`**
    *   **Responsibility:** To provide real-time updates on the status of a Scene. This is used to update UI elements, like changing a status dot from "Starting" (yellow) to "Running" (green).
    *   **Parameters:** The ID of the Scene, a string representing the new status (e.g., `RUNNING`), and a human-readable message.

*   **`ActiveSceneChanged(scene_id, scene_name)`**
    *   **Responsibility:** To inform the extension that the active Scene has changed. This is the primary signal for the extension to update its top bar indicator text.
    *   **Parameters:** The ID and display name of the newly active Scene.

### 4. D-Bus Properties

Properties are attributes of the D-Bus service that clients can read to get the current state. They are less flexible than methods but are useful for simple, frequently accessed values.

**Key Properties:**

*   **`ActiveSceneID` (Read-only)**
    *   **Responsibility:** To expose the unique ID of the currently active Scene. This provides a simple way for the extension to query the current state without a full method call. The value of this property must be updated by the Main Application whenever the `ActiveSceneChanged` signal is emitted.

*   **`Version` (Read-only)**
    *   **Responsibility:** To expose the version number of the Main Application. This allows the extension to check for API compatibility and guide the user to update if there is a mismatch.