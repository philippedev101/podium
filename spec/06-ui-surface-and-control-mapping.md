# `spec/06-ui-surface-and-control-mapping.md`

## UI Surface and Control Mapping

### 1. Overview

This document provides a comprehensive mapping of every Podium feature to its specific location within the user interface. It defines *where* the user will find the controls for each action, spanning both the **Main Application (Dashboard)** and the **GNOME Shell Extension**. This ensures a logical, consistent, and discoverable user experience.

### 2. Main Application (Podium Dashboard)

The main dashboard is a standalone `Gtk.ApplicationWindow` that serves as the central hub for all configuration and management tasks.

#### 2.1. Main Window: Header Bar

*   **Surface:** The `Gtk.HeaderBar` at the top of the main window.
*   **Controls:**
    *   **"New Play" Button:**
        *   **Control:** `Gtk.Button` with "plus" icon.
        *   **Action:** Opens a dialog to create a new top-level Play.
    *   **"New Scene" Button:**
        *   **Control:** `Gtk.Button` with "plus-square" icon and "New Scene" text.
        *   **Action:** Opens the "Create New Scene" screen/dialog.
    *   **Main Menu ("Hamburger" Button):**
        *   **Control:** `Gtk.MenuButton`.
        *   **Action:** Opens a popover containing global application actions:
            *   "Import Scene..."
            *   "Global Settings" (opens settings dialog)
            *   "About Podium"
            *   "Quit"

#### 2.2. Main Window: Sidebar (Left Pane)

*   **Surface:** A `Gtk.ScrolledWindow` containing a `Gtk.ListBox` on the left side of the main window.
*   **Controls:**
    *   **Play List:**
        *   **Control:** A list of expandable `Gtk.Expander` rows, one for each Play.
        *   **Action:** Displays the name of the Play. Clicking expands/collapses the list of Scenes within it.
    *   **Scene List:**
        *   **Control:** `Gtk.ListBoxRow` for each Scene, nested under its parent Play. Each row contains a status icon and the Scene name.
        *   **Action:** Selecting a Scene row makes it the active item, displaying its details in the Main Content Area.
    *   **"All Scenes" Filter:**
        *   **Control:** A static `Gtk.ListBoxRow` at the top of the list.
        *   **Action:** When selected, the Main Content Area shows a grid or list of all Scenes from all Plays.

#### 2.3. Main Window: Main Content Area (Right Pane)

*   **Surface:** The large central area of the window, whose content changes based on the sidebar selection.
*   **Controls (when a Scene is selected):**
    *   **Scene Header:**
        *   **Control:** A large title label showing the selected Scene's name and its custom icon.
    *   **Action Buttons:**
        *   **Control:** A row of prominent `Gtk.Button`s.
        *   **Actions:** "Start/Stop", "Switch To" (if running), "Edit Scene".
    *   **Status Display:**
        *   **Control:** A `Gtk.Box` containing a status indicator (colored dot) and a text label (e.g., "Running on Workspace 3").
    *   **Resource Monitoring Display:**
        *   **Control:** A section with labels and progress bars for "CPU Usage" and "RAM Usage".
    *   **Applications List:**
        *   **Control:** A `Gtk.ListBox` showing all applications configured for this Scene, with a toggle switch next to each for its "auto-launch" status.
    *   **Logs/Output Viewer:**
        *   **Control:** An optional, expandable section at the bottom showing logs for the selected Scene.

#### 2.4. Project Configuration Screen

*   **Surface:** A separate dialog window (`Gtk.Dialog` or `Adw.PreferencesWindow`) that opens when the user clicks "New Scene" or "Edit Scene."
*   **Controls:**
    *   **Tabs:** A tabbed interface (`Gtk.Notebook` or `Adw.TabView`).
        *   **"General" Tab:** Controls for Scene `Name` and custom `Icon` selection.
        *   **"Environment" Tab:** Controls to add/edit/remove `Environment Variables`.
        *   **"Applications" Tab:** The "App Store" interface, with a list of available apps to check/uncheck for installation.
        *   **"Workspace" Tab:** Controls for the workspace strategy (`Static`/`Dynamic`), pinning to a workspace number, and pinning to a monitor.
        *   **"Advanced" Tab:** Text boxes and file pickers for managing `Volumes` and `Init Hooks`.

#### 2.5. Deletion Confirmation Dialog

*   **Surface:** A modal `Gtk.MessageDialog` that appears when the user attempts to delete a Play or Scene.
*   **Controls:**
    *   **Informational Text:** "Are you sure you want to delete 'My Scene'?"
    *   **Checkboxes (for Scene deletion):**
        *   `[ ] Delete the container from Podman.`
        *   `[ ] Delete the project folder from the host filesystem at /path/to/project.` (This is an example, path would be dynamic)
    *   **Action Buttons:** "Cancel" and "Delete".

### 3. GNOME Shell Extension

The extension injects UI into the shared GNOME Shell.

#### 3.1. Top Bar / Panel

*   **Surface:** The main GNOME panel at the top of the screen.
*   **Controls:**
    *   **Main Indicator (`PanelMenu.Button`):**
        *   **Control:** A single, persistent clickable area in the right-hand section of the panel.
        *   **Content:** An icon (the Podium logo) and a text label displaying the name of the currently active Scene (or a generic "Podium" if none is active).
        *   **Action:** Opens the main Popup Menu.

#### 3.2. Main Popup Menu

*   **Surface:** The `PopupMenu` that appears when the user clicks the Top Bar Indicator.
*   **Controls:**
    *   **Active Scene Section:**
        *   **Control:** A non-clickable `PopupMenuItem` showing the active Scene's name and status.
        *   **Action:** Provides quick actions for the active scene, such as a "Stop Scene" button.
    *   **Plays/Scenes List:**
        *   **Control:** A series of `PopupSubMenuMenuItem`s, one for each Play.
        *   **Action:** Hovering or clicking a Play submenu reveals a list of its associated Scenes.
    *   **Scene Items:**
        *   **Control:** A `PopupMenuItem` for each Scene.
        *   **Action:** Clicking a Scene item immediately triggers the "Launch Scene" or "Switch To Scene" action.
    *   **"Open Podium Dashboard" Button:**
        *   **Control:** A `PopupMenuItem` at the bottom of the menu.
        *   **Action:** Launches the main GTK application.

#### 3.3. Quick Switcher

*   **Surface:** A modal, search-style dialog that appears over the center of the screen.
*   **Controls:**
    *   **Trigger:** A global keyboard shortcut (e.g., `Super+P`).
    *   **Search Entry:** A text box where the user can type to filter the list of Scenes.
    *   **Scene List:** A vertical list of all available Scenes that updates as the user types.
    *   **Action:** Pressing `Enter` on a selected Scene triggers the "Launch Scene" or "Switch To Scene" action. Pressing `Escape` closes the switcher.

#### 3.4. System Notifications

*   **Surface:** Standard GNOME desktop notifications.
*   **Controls:**
    *   **Trigger:** Not used, per user decision. The extension will *not* create desktop notifications for start/stop events. It will only use them for critical, unrecoverable errors that occur within the extension itself.