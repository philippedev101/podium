# `spec/22-import-export-data-responsibilities.md`

## Import/Export Data Responsibilities

### 1. Overview

This document lists the responsibilities for the "Import Scene" and "Export Scene" features in **Podium**. This functionality allows users to easily share their Scene configurations with others or back them up. The process must be self-contained, ensuring that a single exported file contains all the necessary information to perfectly replicate a Scene on another machine.

The `SceneManager` in the Core Logic Library is responsible for orchestrating the import and export processes.

### 2. Export Responsibilities

The "Export Scene" feature is responsible for bundling all configuration data for a single Scene into one portable file.

*   **File Format:**
    *   **Responsibility:** To use a standard, human-readable file format.
    *   **Implementation:** The exported file will be a **YAML file (`.yml`)**. YAML is chosen for its excellent readability, support for comments, and ability to represent complex nested data structures cleanly.

*   **Data Aggregation:**
    *   **Responsibility:** To gather all configuration data from both the `distrobox.ini` and `metadata.json` files for the selected Scene.
    *   **Implementation:** The export function will read both configuration files and combine their contents into a single, structured data object before serializing it to YAML.

*   **Self-Containment:**
    *   **Responsibility:** To ensure the exported file is fully self-contained and does not rely on any external files (except for the container image itself).
    *   **Implementation:** The YAML file must include the *entire contents* of the `distrobox.ini` section for that Scene, not just a link to it. All metadata, including custom icon names (but not the icon files themselves), environment variables, and application lists, must be included.

*   **Metadata Header:**
    *   **Responsibility:** To include metadata about the export itself.
    *   **Implementation:** The YAML file will contain a header section with information like the application that generated it (`app: podium`), the version of the export format (`version: 1.0`), and the date of export.

### 3. Exported File Schema

The exported `.yml` file for a Scene will have the following top-level keys and responsibilities:

*   **`podium_export_version`:** (String) The version of the export schema. This is used for future data migrations.

*   **`exported_by`:** (String) The name and version of the application that created the file (e.g., "Podium v1.0.0").

*   **`scene_metadata`:** (Object) An object containing all the key-value pairs from the Scene's `metadata.json` file. This includes:
    *   `name`
    *   `icon`
    *   `applications` (the full array of application objects)
    *   `environment_variables`
    *   `workspace` settings (pinning, etc.)

*   **`container_definition`:** (Object) An object containing all the key-value pairs from the Scene's section in the `distrobox.ini` file. This includes:
    *   `image`
    *   `additional_packages`
    *   `init_hooks`
    *   `volumes`
    *   All other advanced Distrobox settings.

**Example Exported `MyWebApp.yml` File:**
```yaml
podium_export_version: "1.0"
exported_by: "Podium v1.0.0"

scene_metadata:
  name: "My Web App"
  icon: "web-browser-symbolic"
  applications:
    - id: "nodejs"
      source: "apt"
      autolaunch: false
    - id: "code"
      source: "apt"
      autolaunch: true
  workspace:
    mode: "static"
    pinned_workspace: 3

container_definition:
  image: "ubuntu:24.04"
  additional_packages: "nodejs code"
  init_hooks: "npm install -g pnpm"
```

### 4. Import Responsibilities

The "Import Scene" feature is responsible for parsing an exported YAML file and creating a new Scene from it.

*   **File Selection:**
    *   **Responsibility:** To allow the user to select an exported `.yml` file from their filesystem.
    *   **Implementation:** The main dashboard will have an "Import Scene..." button that opens a standard `Gtk.FileChooserDialog`.

*   **Data Validation:**
    *   **Responsibility:** To validate the contents of the selected file to ensure it is a valid Podium export file.
    *   **Implementation:** The import function must check for the presence and version of the `podium_export_version` key. If the key is missing or the version is from a future, incompatible version of Podium, the import must fail with a clear error message.

*   **Conflict Resolution:**
    *   **Responsibility:** To handle cases where a Scene with the same name already exists.
    *   **Implementation:** If the `name` in the `scene_metadata` section of the YAML file conflicts with an existing Scene name, the application must display a dialog prompting the user to either **"Cancel"**, **"Overwrite Existing Scene"**, or **"Import as New Scene (and rename)"**.

*   **Scene Creation:**
    *   **Responsibility:** To use the data from the imported file to create a new Scene.
    *   **Implementation:** Upon successful validation and conflict resolution, the importer will:
        1.  Create a new `distrobox.ini` file using the data from the `container_definition` section.
        2.  Create a new `metadata.json` file using the data from the `scene_metadata` section.
        3.  Trigger the standard "Scene Creation Workflow" (`spec/14-project-creation-workflow.md`), which will create the container and add the Scene to the UI in the `STOPPED` state.