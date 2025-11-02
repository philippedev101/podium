# `spec/12-gnome-shell-interface.md`

## GNOME Shell Interface Specification

### 1. Overview

This document specifies how the **Podium GNOME Shell Extension** interfaces with the GNOME Shell's internal JavaScript APIs (provided by Mutter and GJS). The extension's primary role is to act as a privileged agent within the shell process, performing actions that a standard application cannot.

All interactions with the shell will be performed using the official GJS bindings for Mutter's `Meta` objects and the `Main` UI library. The extension must not attempt to use external command-line tools for these tasks.

### 2. Required Interactions and APIs

The GNOME Shell Extension must implement the following responsibilities using the specified APIs.

#### 2.1. Workspace Management

*   **Responsibility:** To programmatically switch the user's view to a specific workspace.
    *   **Method:** A function like `switchToWorkspace(index)`.
    *   **API:** `global.workspace_manager.get_workspace_by_index(index).activate(global.get_current_time())`
    *   **Usage:** This is the core function for automatically navigating the user to a Scene's designated workspace. The `index` will be provided by the Main Application via a D-Bus call. The extension must include a check to ensure the index is valid before attempting to activate it.

*   **Responsibility:** To programmatically create a new workspace if required.
    *   **Method:** A function like `ensureWorkspaceExists(index)`.
    *   **API:** The extension cannot directly "create" a workspace in dynamic mode. Instead, it must trigger creation. The recommended, most stable method is to move a temporary, invisible window to the desired new workspace index, which will cause Mutter to create the workspace.
    *   **Usage:** Called when a user has pinned a Scene to a workspace number that does not yet exist.

*   **Responsibility:** To programmatically set the name of a workspace.
    *   **Method:** A function like `nameWorkspace(index, name)`.
    *   **API:** This is not a direct API call but is achieved by writing to a GSettings key. The extension will use the `Gio.Settings` object to set the `org.gnome.desktop.wm.preferences.workspace-names` key.
    *   **Usage:** To label workspaces with the name of the running Scene (e.g., "Workspace 2: Web Dev"), providing clear visual context for the user. The extension must first read the existing list of names, modify the name at the specified index, and then write the entire list back.

#### 2.2. Monitor and Display Information

*   **Responsibility:** To query the layout and number of connected monitors.
    *   **Method:** A function like `getMonitorLayout()`.
    *   **API:** `Main.layoutManager.monitors`
    *   **Usage:** To provide the Main Application (via a D-Bus method) with a list of available monitors so the user can "pin" a Scene to a specific screen in the UI. The returned data for each monitor must include its index, resolution, and a human-readable name.

*   **Responsibility:** To move an application window to a specific monitor.
    *   **Method:** A function like `moveWindowToMonitor(window, monitorIndex)`.
    *   **API:** `window.move_frame(monitor.x + new_x, monitor.y + new_y)`
    *   **Usage:** If a Scene is pinned to a non-primary monitor, the extension will be responsible for iterating through the Scene's application windows after they launch and moving them to the correct monitor's coordinate space. This is a "best effort" feature and may have visual artifacts (windows jumping).

#### 2.3. Window and Application State

*   **Responsibility:** To query the state of all open windows.
    *   **Method:** A function like `getActiveWindows()`.
    *   **API:** `global.get_window_actors()` or iterating through all workspaces via `global.workspace_manager` and calling `workspace.list_windows()`.
    *   **Usage:** To implement the "Smart Launch" feature. The extension will use this to determine if a Scene's applications are already running, allowing it to inform the Main Application to trigger a "switch" instead of a "launch."

#### 2.4. Global Keyboard Shortcut Registration

*   **Responsibility:** To register a system-wide keyboard shortcut.
    *   **Method:** A function like `registerQuickSwitcherShortcut()`.
    *   **API:** `Main.wm.addKeybinding()`
    *   **Usage:** To register the `Super+P` shortcut (or a user-configurable alternative) that will trigger the display of the "Quick Switcher" dialog. The extension is solely responsible for this, as a standard application cannot register global shortcuts that work when it is not in focus.

### 3. Boundary of Responsibilities

*   **The extension WILL interact directly with:**
    *   The Mutter Window Manager (`Meta`) for window and workspace information.
    *   The Shell UI Library (`Main`, `St`) for creating its own UI elements.
    *   The `Gio.Settings` object for reading and writing GNOME configuration keys.

*   **The extension will NOT interact directly with:**
    *   The Podman API.
    *   The `distrobox` command-line tool.
    *   The application's configuration files (`.ini`, `.json`).

This strict separation ensures that the extension remains a lightweight, stable, and secure interface to the GNOME Shell, delegating all other logic to the Main Application where it can be handled safely in a separate process.