# `spec/09-gnome-extension-ui-responsibilities.md`

## GNOME Extension UI Responsibilities

### 1. Overview

This document lists the responsibilities of the **Podium GNOME Shell Extension** regarding its user interface. The extension's UI is lightweight and designed for quick, contextual interactions directly from the desktop shell. It serves as the primary "remote control" for the Podium Main Application. All UI elements created by the extension must be rendered using the Shell Toolkit (St) and integrated into existing GNOME Shell surfaces.

### 2. Top Bar Indicator

*   **UI Component:** `PanelMenu.Button`
*   **Location:** In the right-hand section of the main GNOME panel (top bar).
*   **Responsibilities:**
    1.  **Provide a Persistent Entry Point:** To serve as the single, always-visible entry point for all Podium interactions within the shell.
    2.  **Display Active Scene Status:** To render an icon and a text label that clearly indicates the name of the currently active Scene.
    3.  **Reflect Scene State:** To visually change based on the active Scene's state. This includes:
        *   Displaying a generic icon and text (e.g., "Podium") when no Scene is active.
        *   Displaying the name of the Scene when it is `RUNNING`.
        *   Potentially changing the color or showing a status icon (e.g., a spinner) when a Scene is `STARTING` or `STOPPING`.
    4.  **Indicate Connection Status:** To show a "disconnected" or error state if it cannot communicate with the Main Application's D-Bus service.
    5.  **Open the Main Popup Menu:** To act as the clickable target that opens the main menu for launching and managing Scenes.

### 3. Main Popup Menu

*   **UI Component:** `PopupMenu`
*   **Location:** Attached to and appears below the Top Bar Indicator when clicked.
*   **Responsibilities:**
    1.  **Display Active Scene Controls:** To provide a dedicated, non-clickable section at the top of the menu that summarizes the currently `RUNNING` Scene and provides contextual actions for it, such as a "Stop Scene" button.
    2.  **List All Plays and Scenes:** To render a hierarchical list of all available Plays and their nested Scenes, fetched from the Main Application via D-Bus. Plays will be represented as submenus (`PopupSubMenuMenuItem`).
    3.  **Enable Scene Launching:** To make each Scene item in the menu a clickable action. Clicking a `STOPPED` Scene will trigger the `LaunchScene` D-Bus method.
    4.  **Enable Scene Switching:** To make each Scene item for a `RUNNING` Scene a clickable action. Clicking it will trigger the `SwitchToScene` D-Bus method, which will request a workspace switch.
    5.  **Provide Access to the Dashboard:** To include a static menu item at the bottom, such as "Open Podium Dashboard," which launches the main GTK application.

### 4. Quick Switcher Dialog

*   **UI Component:** A custom modal dialog created using Shell Toolkit (`St`) components, likely extending `ModalDialog.ModalDialog`.
*   **Location:** Appears centered on the primary monitor, overlaying the desktop.
*   **Responsibilities:**
    1.  **Register a Global Keyboard Shortcut:** To register a system-wide keyboard shortcut (e.g., `Super+P`) that will open the Quick Switcher dialog.
    2.  **Display a Searchable List:** To present a text entry field and a scrollable list of all available Scenes.
    3.  **Filter Scenes:** To filter the list of Scenes in real-time as the user types into the search field.
    4.  **Handle User Input:** To allow the user to navigate the list with arrow keys and select a Scene by pressing `Enter`.
    5.  **Trigger Scene Launch/Switch:** Upon selection, to trigger the appropriate D-Bus method (`LaunchScene` or `SwitchToScene`) for the chosen Scene.
    6.  **Dismissal:** To close automatically when a Scene is launched, when the `Escape` key is pressed, or when the user clicks outside the dialog.

### 5. System Notifications

*   **UI Component:** Standard GNOME Shell notifications (`Main.notify`).
*   **Location:** The on-screen notification banners and the notification list in the calendar popover.
*   **Responsibilities:**
    1.  **Report Critical Errors Only:** The extension is responsible for using notifications **only** to report critical internal errors that prevent it from functioning (e.g., "Could not connect to the Podium service. Please ensure the main application is running.").
    2.  **DO NOT Use for Standard Operations:** The extension must **not** generate notifications for routine actions like "Scene starting..." or "Scene stopped," as this functionality is handled by the UI feedback within the Top Bar Indicator and the Main Application. This avoids notification spam.