# `spec/08-project-config-screen-layout.md`

## Scene Configuration Screen Layout Schema

### 1. Overview

This document provides a blueprint for the Scene Configuration Screen. This screen is presented to the user when they create a new Scene or edit an existing one. It will be implemented as a modal `Adw.PreferencesWindow`, which is the standard dialog for application settings in modern GNOME applications.

The window will use a responsive layout with a sidebar for navigation on wider screens, which automatically switches to a stacked view on narrower screens.

### 2. Widget Hierarchy

The following represents the structured layout of the configuration window.

```
Adw.PreferencesWindow
├── Adw.HeaderBar
│   ├── Gtk.Button ("Cancel")
│   └── Gtk.Button ("Save", styled as suggested-action)
│
└── Adw.PreferencesPage
    ├── Adw.PreferencesGroup (id=general_group, title="General")
    │   ├── Adw.ActionRow (for Scene Name)
    │   │   └── Gtk.Entry
    │   ├── Adw.ActionRow (for Parent Play)
    │   │   └── Gtk.DropDown
    │   └── Adw.ActionRow (for Custom Icon)
    │       └── Gtk.Button (opens icon chooser)
    │
    ├── Adw.PreferencesGroup (id=applications_group, title="Applications")
    │   ├── Gtk.Label (description text)
    │   ├── Adw.PreferencesGroup ("App Store")
    │   │   └── Gtk.FlowBox (or Gtk.GridView, for app icons)
    │   │       └── Gtk.CheckButton (for each available app)
    │   └── Adw.PreferencesGroup ("Installed Applications")
    │       └── Gtk.ListBox
    │           └── Adw.ActionRow (for each installed app)
    │               ├── Gtk.Switch (for auto-launch)
    │               └── Gtk.Button ("Remove")
    │
    ├── Adw.PreferencesGroup (id=environment_group, title="Environment")
    │   ├── Gtk.ListBox (id=env_var_list)
    │   │   └── Adw.ActionRow (for each environment variable)
    │   │       ├── Gtk.Entry (for variable name)
    │   │       └── Gtk.Entry (for variable value)
    │   └── Gtk.Button ("Add Variable")
    │
    ├── Adw.PreferencesGroup (id=workspace_group, title="Workspace")
    │   ├── Adw.ComboRow (for Workspace Mode)
    │   ├── Adw.ActionRow (for Pinned Workspace)
    │   │   └── Gtk.SpinButton
    │   └── Adw.ComboRow (for Pinned Monitor)
    │
    └── Adw.PreferencesGroup (id=advanced_group, title="Advanced")
        ├── Adw.ExpanderRow (for Volumes)
        │   └── Gtk.ListBox
        │       └── G-C-R-O-W (for each volume) // Gtk.Entry and Gtk.Button
        └── Adw.ExpanderRow (for Init Hooks)
            └── Gtk.TextView
```

### 3. Detailed Component Descriptions

#### 3.1. `Adw.PreferencesWindow` (Main Container)

*   **Purpose:** The top-level dialog window. It provides the standard look and feel for a settings dialog in GNOME, including responsive behavior.
*   **Header Bar:**
    *   **"Cancel" `Gtk.Button`:** Positioned at the start. Discards all changes and closes the window.
    *   **"Save" `Gtk.Button`:** Positioned at the end. Styled with the `.suggested-action` CSS class to appear prominent (blue). Saves all changes, closes the window, and triggers the Scene update logic.

#### 3.2. `Adw.PreferencesGroup` (Sections)

The window content is organized into logical groups, each with a title.

*   **"General" Group:**
    *   **Scene Name `Adw.ActionRow`:** Contains a `Gtk.Label` "Name" and a `Gtk.Entry` text box for the user to type the Scene's name. This is the only mandatory field.
    *   **Parent Play `Adw.ComboRow`:** Contains a label "Play" and a `Gtk.DropDown` to select the parent Play from a list of existing Plays.
    *   **Custom Icon `Adw.ActionRow`:** Contains a `Gtk.Label` "Icon," an `Gtk.Image` showing the current icon, and a `Gtk.Button` to open an icon selection dialog.

*   **"Applications" Group:**
    *   **"App Store" Sub-Group:**
        *   **Purpose:** A catalog of commonly used applications that the user can quickly add to the Scene.
        *   **Control:** A `Gtk.FlowBox` or `Gtk.GridView` displaying a grid of `Gtk.CheckButton`s. Each check button will have an icon and the name of an application (e.g., "Firefox," "Git"). Checking a box adds the application to the "Installed Applications" list below.
    *   **"Installed Applications" Sub-Group:**
        *   **Purpose:** Manages the applications that are part of the Scene.
        *   **Control:** A `Gtk.ListBox`. Each application is represented by an `Adw.ActionRow`.
        *   **Row Content:**
            *   The application's icon and name.
            *   A `Gtk.Switch` on the far right to toggle the "Auto-launch on start" property for that app.
            *   A "Remove" `Gtk.Button` to uninstall the application from the Scene's container and remove it from the list.

*   **"Environment" Group:**
    *   **Purpose:** Allows the user to define custom environment variables.
    *   **Control:** A `Gtk.ListBox` where each `Adw.ActionRow` contains two `Gtk.Entry` widgets (one for the variable KEY, one for the VALUE) and a "Remove" button.
    *   **"Add Variable" Button:** A `Gtk.Button` below the list that adds a new, empty row to the list box.

*   **"Workspace" Group:**
    *   **Purpose:** Configures how the Scene integrates with GNOME Workspaces.
    *   **Workspace Mode `Adw.ComboRow`:** A dropdown row to select the workspace strategy. Choices: "Static (Pinned)," "Dynamic (Use Next Empty)," "Dynamic (Always Create New)."
    *   **Pinned Workspace `Adw.ActionRow`:** This row is only sensitive if "Static" mode is selected. It contains a `Gtk.SpinButton` for the user to select a workspace number (e.g., 1-10).
    *   **Pinned Monitor `Adw.ComboRow`:** A dropdown row populated with the names of the user's currently connected monitors (e.g., "Monitor 1: Dell," "Monitor 2: LG"). The user can pin the Scene to a specific monitor.

*   **"Advanced" Group:**
    *   **Purpose:** For power-user features that are not commonly needed.
    *   **Volumes `Adw.ExpanderRow`:** An expandable section titled "Volumes." When expanded, it reveals a `Gtk.ListBox` similar to the Environment Variables group, allowing the user to add/remove volume mounts (Host Path -> Container Path).
    *   **Init Hooks `Adw.ExpanderRow`:** An expandable section titled "Init Hooks." When expanded, it reveals a multi-line `Gtk.TextView` where the user can paste shell commands to be executed during the container's creation.

### 4. Visual Flow and Responsiveness

*   **Wide Window:** The sidebar navigation (listing the group titles like "General," "Applications," etc.) is visible on the left. The content of the selected group is shown on the right.
*   **Narrow Window:** The sidebar collapses, and the view switches to a stacked list. The user scrolls vertically through all the `Adw.PreferencesGroup` sections. This is handled automatically by `Adw.PreferencesWindow`.
*   **Interaction:** Changing a setting (e.g., flipping a switch) updates the application's internal state immediately, but the changes are only committed and saved to disk when the user clicks the "Save" button in the header bar. Clicking "Cancel" discards all changes made since the window was opened.