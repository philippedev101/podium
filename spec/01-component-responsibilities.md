Of course. Here is the regenerated specification document, updated to reflect the new terminology and project identity.

---

# `spec/01-component-responsibilities.md`

## Component Responsibility Matrix for Podium

### 1. Overview

This document defines the strict separation of responsibilities between the two primary components of the **Podium** application: the **Main Application** (the "backend" and dashboard) and the **GNOME Shell Extension** (the "frontend" integration). This separation is critical for stability, performance, and maintainability.

The core architectural principle is that the **Main Application** is the "engine" that performs all heavy lifting and state management for Plays and Scenes. The **GNOME Shell Extension** is a lightweight "controller" that handles deep integration with the desktop user interface, acting as a remote control for the engine.

### 2. The Main Application (Python/GTK)

The Main Application is a standalone desktop application that runs as a separate process from the GNOME Shell. It is the central authority for all Scene configuration and container management.

**Core Responsibilities:**

*   **Play & Scene Lifecycle Management:**
    *   Creating, reading, updating, and deleting the configurations for Plays and their associated Scenes.
    *   Executing the entire lifecycle of a Scene: `Starting`, `Running`, `Stopping`, `Error`, etc.

*   **Configuration & State Management:**
    *   Parsing and writing the `distrobox.ini` files that define the container for each Scene.
    *   Parsing and writing the `metadata.json` files that store Podium-specific settings (custom icons, pinned workspaces, disabled apps, environment variables, etc.).
    *   Reconciling any differences between the `.ini` and `.json` files to maintain a consistent state.

*   **Container Engine & Distrobox Interface:**
    *   All communication with the Podman service via its REST API (for starting, stopping, and monitoring containers).
    *   Executing all `distrobox` command-line tools (`distrobox-assemble`, `distrobox-enter`, `distrobox-export`) to create containers, install applications, and export launchers.

*   **Business Logic:**
    *   Implementing the logic for adding, removing, enabling, and disabling applications within a Scene.
    *   Handling the "clone" feature by duplicating a Scene's configuration.
    *   Managing the import and export of Scene configurations.

*   **Serving the D-Bus API:**
    *   Providing a well-defined D-Bus service that the GNOME Shell Extension can connect to.
    *   Exposing methods for the extension to query data (e.g., `GetPlays`, `GetScenesForPlay`, `GetSceneStatus`).
    *   Exposing methods for the extension to request actions (e.g., `LaunchScene`, `StopScene`).
    *   Emitting D-Bus signals to notify the extension of any state changes (e.g., `ActiveSceneChanged`).

*   **Main User Interface (The "Podium Dashboard"):**
    *   Displaying the primary dashboard window where users can see a list of all their Plays and Scenes.
    *   Providing the detailed configuration screens for creating and editing Plays, Scenes, applications, and settings.
    *   Displaying status information, resource usage, and logs.

*   **Command-Line Interface (CLI):**
    *   Providing a command-line interface that allows users to script and manage Plays and Scenes from the terminal. This CLI interacts with the same core logic library as the GUI.

### 3. The GNOME Shell Extension (GJS)

The GNOME Shell Extension is a lightweight plugin that runs directly inside the GNOME Shell process. Its sole purpose is to provide deep integration with the desktop shell and act as a remote control for the Main Application. **It contains no business logic.**

**Core Responsibilities:**

*   **Desktop User Interface Rendering:**
    *   Creating and managing the top bar indicator (`PanelMenu.Button`) that displays the currently active Play or Scene.
    *   Creating and populating the popup menu that appears when the user clicks the top bar indicator, listing available Scenes and their applications for quick launching.

*   **Desktop Integration & Control:**
    *   Registering the global keyboard shortcut (e.g., `Super+P`) for the "Quick Scene Switcher."
    *   Programmatically switching GNOME workspaces by making calls to the Mutter/Shell API, as directed by the Main Application.
    *   Programmatically naming GNOME workspaces to match the active Scene name.
    *   Querying the system for multi-monitor layout information to assist with window placement.

*   **Client for the D-Bus API:**
    *   Connecting to the D-Bus service provided by the Main Application on startup.
    *   Calling D-Bus methods to fetch the data it needs to display (e.g., calling `GetPlays` and `GetScenesForPlay` to populate its menus).
    *   Subscribing to D-Bus signals to receive real-time updates (e.g., listening for the `ActiveSceneChanged` signal to update its top bar label).
    *   Calling D-Bus methods to request actions on behalf of the user (e.g., when a user clicks "Launch Scene: Coding" in the top bar menu, the extension calls the `LaunchScene` method on the main app's D-Bus service).

*   **Graceful Degradation:**
    *   Detecting whether the Main Application's D-Bus service is available.
    *   If the service is not available, the extension must enter a "degraded" state, for example by showing a "Podium Disconnected" status in the top bar and disabling its menus.

### 4. What the Extension Must NOT Do

To ensure the stability and performance of the user's desktop, the GNOME Shell Extension is strictly prohibited from:

*   **Executing long-running or blocking tasks:** All commands like `podman`, `distrobox`, or any significant file I/O must be delegated to the Main Application via an asynchronous D-Bus call.
*   **Managing configuration files:** The extension must never read or write `.ini` or `.json` files directly. It must always request this information from the Main Application.
*   **Containing business logic:** All decision-making logic (e.g., how to clone a Scene, what to do when an installation fails) resides in the Main Application. The extension only displays data and forwards user requests.
*   **Blocking the main UI thread:** All D-Bus calls made by the extension must be asynchronous to ensure the GNOME Shell UI never freezes.