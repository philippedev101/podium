# `spec/04-configuration-data-model.md`

## Configuration Data Model

### 1. Overview

This document describes the data storage model for all **Podium** configurations. The architecture uses a two-file system for each Scene to cleanly separate the low-level container definition from the high-level application metadata. This approach allows users to manually edit the standard `distrobox.ini` file while enabling the application to store rich, structured data in a separate file.

All configuration files will be stored in a central directory, for example, `~/.config/podium/`.

### 2. The `distrobox.ini` File

This file is the source of truth for the **container's definition and build process**. It uses the standard INI format and only contains keys that the `distrobox-assemble` command understands. The Podium application is responsible for generating and updating this file based on user choices in the UI.

**File Location:** `~/.config/podium/scenes/MyScene.ini`

**Responsibilities:**
*   **Container Image:** Defines the base OS image for the Scene's container (e.g., `ubuntu:24.04`).
*   **Core Packages:** Lists the essential packages to be installed inside the container via the native package manager (e.g., `git`, `code`, `firefox`). This list is managed by the "App Store" feature.
*   **Init Hooks:** Stores shell commands to be run during the container's creation process.
*   **Advanced Container Settings:** Stores all other low-level Distrobox settings, such as volumes, rootful mode, etc.

**Example: `MyWebDevScene.ini`**
```ini
[MyWebDevScene]
image = ubuntu:24.04
additional_packages = firefox code git nodejs
init_hooks = npm install -g yarn
```

### 3. The `metadata.json` File

This file is the source of truth for all **Podium-specific metadata and user preferences** related to a Scene. It uses the JSON format to allow for structured and nested data. This file is managed exclusively by the Podium application.

**File Location:** `~/.config/podium/metadata/MyScene.json`

**Responsibilities:**

*   **Scene Identity:**
    *   `name`: The human-readable display name of the Scene.
    *   `id`: A unique, immutable identifier (e.g., a UUID) for the Scene.
    *   `play_id`: The ID of the parent Play this Scene belongs to, for organizational purposes.
    *   `icon`: The path to a custom icon or the name of a system icon for this Scene.

*   **Application Management:**
    *   `applications`: An array of objects, where each object represents an application within the Scene. This is the master list.
    *   For each application, it will store:
        *   `id`: The package name (e.g., `firefox`).
        *   `source`: The installation source (`apt`, `flatpak`, `snap`, `appimage`).
        *   `autolaunch`: A boolean indicating if this app should be launched automatically when the Scene starts. This is how the "disabled apps" feature is implemented.

*   **Environment Configuration:**
    *   `environment_variables`: A key-value map of custom environment variables to be set when launching applications for this Scene.

*   **GNOME Workspace Integration:**
    *   `workspace_mode`: A string indicating the user's preferred workspace behavior (`static`, `dynamic-new`, `dynamic-reuse`).
    *   `pinned_workspace`: An integer for the workspace number if `workspace_mode` is `static`.
    *   `pinned_monitor`: An integer for the monitor index this Scene should appear on.

*   **Version Tracking:**
    *   `format_version`: A version number for the metadata file itself, to be used by the data migration strategy.

**Example: `MyWebDevScene.json`**
```json
{
  "format_version": "1.0",
  "id": "uuid-for-mywebdevscene",
  "name": "My Web Dev Scene",
  "play_id": "uuid-for-work-play",
  "icon": "application-x-javascript",
  "applications": [
    {
      "id": "firefox",
      "source": "apt",
      "autolaunch": true
    },
    {
      "id": "code",
      "source": "apt",
      "autolaunch": true
    },
    {
      "id": "git",
      "source": "apt",
      "autolaunch": false
    },
    {
      "id": "com.spotify.Client",
      "source": "flatpak",
      "autolaunch": false
    }
  ],
  "environment_variables": {
    "NODE_ENV": "development",
    "API_KEY": "..."
  },
  "workspace": {
    "mode": "static",
    "pinned_workspace": 2,
    "pinned_monitor": 0
  }
}
```

### 4. Play Configuration

Plays are simpler and only require a metadata file for their configuration, as they do not have a corresponding container.

**File Location:** `~/.config/podium/plays/MyPlay.json`

**Responsibilities:**
*   `id`: A unique, immutable identifier for the Play.
*   `name`: The human-readable display name of the Play.
*   `order`: An integer used to determine the display order of Plays in the UI.

**Example: `WorkPlay.json`**
```json
{
  "id": "uuid-for-work-play",
  "name": "Work",
  "order": 0
}
```