# `spec/07-main-app-window-layout.md`

## Main Application Window Layout Schema

### 1. Overview

This document provides a blueprint for the widget hierarchy of the main dashboard window of the **Podium** application. The window will be a `Adw.ApplicationWindow` to ensure it adheres to modern GNOME Human Interface Guidelines and integrates seamlessly with system features like dark mode.

The layout is a classic three-pane design: a **Header Bar** at the top, a **Sidebar** on the left for navigation, and a **Main Content Area** on the right that displays the details of the selected item.

### 2. Widget Hierarchy

The following represents the structured layout of the main window in a text-based format.

```
Adw.ApplicationWindow
└── Gtk.Box (orientation=vertical)
    ├── Adw.HeaderBar
    │   ├── Gtk.Box (start-aligned children)
    │   │   ├── Gtk.MenuButton ("New Play")
    │   │   └── Gtk.Button ("New Scene")
    │   └── Gtk.Box (end-aligned children)
    │       └── Gtk.MenuButton ("Main Menu")
    │
    └── Adw.NavigationSplitView
        ├── Adw.NavigationPage (Sidebar)
        │   └── Gtk.ScrolledWindow
        │       └── Gtk.ListBox (id=play_scene_list)
        │           ├── Gtk.ListBoxRow ("All Scenes" filter)
        │           └── Adw.ExpanderRow (for each Play)
        │               └── Gtk.ListBox (for Scenes within the Play)
        │                   └── Gtk.ListBoxRow (for each Scene)
        │
        └── Adw.NavigationPage (Main Content Area)
            └── Adw.ToastOverlay
                └── Adw.StatusPage (id=welcome_page, shown when no Scene is selected)
                └── Gtk.Box (id=scene_details_view, shown when a Scene is selected)
                    ├── Adw.HeaderBar (inline header for the scene)
                    ├── Gtk.Box (id=scene_action_bar)
                    ├── Adw.PreferencesGroup (id=scene_status_group)
                    └── Gtk.Box (id=scene_applications_list)
```

### 3. Detailed Component Descriptions

#### 3.1. `Adw.HeaderBar` (Top of Window)

*   **Purpose:** Provides global application actions.
*   **Start-aligned Children:**
    *   **"New Play" `Gtk.MenuButton`:** A button with a "folder-plus-symbolic" icon. Clicking it opens a small popover with a text entry and a "Create" button to quickly add a new Play.
    *   **"New Scene" `Gtk.Button`:** A prominent button with the label "New Scene." Clicking this will open the full "Project Configuration Screen."
*   **End-aligned Children:**
    *   **"Main Menu" `Gtk.MenuButton`:** A standard "hamburger" menu icon. It contains global actions like "Import Scene," "Global Settings," "About Podium," and "Quit."

#### 3.2. `Adw.NavigationSplitView` (Main Body)

*   **Purpose:** Manages the two-pane layout, allowing the user to resize the sidebar.

#### 3.3. Sidebar (`Adw.NavigationPage`)

*   **Purpose:** The primary navigation element for all Plays and Scenes. It is a scrollable list.
*   **Widget:** `Gtk.ListBox` (ID: `play_scene_list`).
*   **Structure:**
    *   **"All Scenes" Row:** A special, static `Gtk.ListBoxRow` at the top. When selected, the Main Content Area will display a view of all scenes.
    *   **`Adw.ExpanderRow` (per Play):** Each Play is represented by an expander row. The row title displays the Play's name. Clicking the row expands or collapses the list of Scenes it contains.
    *   **`Gtk.ListBoxRow` (per Scene):** Nested inside its parent Play's expander. Each row will contain:
        *   A status indicator `Gtk.Image` (e.g., a colored dot representing `Stopped`, `Running`, etc.).
        *   The Scene's name `Gtk.Label`.
        *   A subtle warning icon `Gtk.Image` that is only visible if the Scene is in the `UPDATING` state.

#### 3.4. Main Content Area (`Adw.NavigationPage`)

*   **Purpose:** Displays the context-sensitive view for the item selected in the sidebar. It is wrapped in an `Adw.ToastOverlay` to allow for non-blocking notifications (e.g., "Scene saved").
*   **Default View (`Adw.StatusPage`, ID: `welcome_page`):**
    *   **Visibility:** Shown on application startup, before any Scene is selected.
    *   **Content:** A welcome message, a large "Create a New Scene" button, and perhaps a smaller "Import Scene..." link.
*   **Scene Details View (`Gtk.Box`, ID: `scene_details_view`):**
    *   **Visibility:** Shown when a user selects a Scene from the sidebar.
    *   **`Adw.HeaderBar` (Inline):** An inline header specific to this view. It will display the Scene's custom icon and its full name as the title.
    *   **Action Bar (`Gtk.Box`, ID: `scene_action_bar`):** A horizontal box below the header containing large, prominent action buttons:
        *   **"Start" / "Stop" `Gtk.Button`:** The primary action button. Its label and icon change based on the Scene's state.
        *   **"Switch To" `Gtk.Button`:** Only visible and sensitive if the Scene state is `RUNNING`.
        *   **"Edit Scene" `Gtk.Button`:** Opens the "Project Configuration Screen."
    *   **Status Group (`Adw.PreferencesGroup`, ID: `scene_status_group`):** A styled group box for displaying detailed status information:
        *   An `Adw.ActionRow` for "Status," showing the text label (e.g., "Running").
        *   An `Adw.ActionRow` for "Workspace," showing the pinned workspace number or "Dynamic."
        *   `Adw.ActionRow`s for resource monitoring (CPU and RAM usage), with `Gtk.ProgressBar` widgets.
    *   **Applications List (`Gtk.Box`, ID: `scene_applications_list`):**
        *   A `Gtk.Label` with the title "Auto-launch Applications."
        *   A `Gtk.ListBox` where each `Adw.ActionRow` represents an application. Each row contains the application's icon, name, and a `Gtk.Switch` to toggle its "auto-launch" status.

### 4. Visual Flow

1.  **On App Start:** The `welcome_page` is visible in the Main Content Area. The sidebar lists all discovered Plays and Scenes.
2.  **User Selects a Scene:** The `welcome_page` is hidden. The `scene_details_view` becomes visible and is populated with the data for the selected Scene.
3.  **User Clicks "Start":** The status indicator in the sidebar and the status label in the Main Content Area both update to "Starting..." (yellow). The "Start" button becomes insensitive.
4.  **Scene is Running:** The status indicators turn green. The "Start" button becomes a "Stop" button. The "Switch To" button becomes visible. Resource monitoring widgets begin to update.
5.  **User Selects Another Scene:** The `scene_details_view` is cleared and re-populated with the data for the new Scene. The process repeats.