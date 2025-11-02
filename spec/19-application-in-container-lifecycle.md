# `spec/19-application-in-container-lifecycle.md`

## Application-in-Container Lifecycle Specification

### 1. Overview

This document specifies the lifecycle of a single **Application** as it exists within the context of a **Scene**. This lifecycle is distinct from the container's lifecycle; it describes the state of a package and its configuration from Podium's perspective.

The state of each application is managed by the `SceneManager` and is stored in the Scene's `metadata.json` file. This allows Podium to track user intent (e.g., "this app should autolaunch") separately from the raw state of the container.

### 2. Defined States

An application within a Scene can be in one of the following logical states. These states are not mutually exclusive and are represented by properties on the application's object in the `metadata.json` file.

#### 2.1. Installation State

This defines whether the application's package is physically present inside the container.

*   **`UNINSTALLED`**
    *   **Description:** The application package does not exist in the container. The application is listed in the "App Store" but has not been added to the Scene.
    *   **Metadata Representation:** The application object does not exist in the `applications` array in `metadata.json`. The package name is not in the `additional_packages` list in `distrobox.ini`.

*   **`PENDING_INSTALL`**
    *   **Description:** The user has added the application to the Scene's configuration, but the container has not yet been created or updated to include it.
    *   **Metadata Representation:** The application object exists in the `applications` array, and its package name is in the `additional_packages` list. The Scene is in a `STOPPED` state.

*   **`INSTALLED`**
    *   **Description:** The application package has been successfully installed inside the container. It is now available to be launched.
    *   **Metadata Representation:** Same as `PENDING_INSTALL`, but the container has been successfully created/updated. The application is verified to be present inside the container.

#### 2.2. Auto-Launch State

This is a user-configurable property that defines whether Podium should automatically start the application when the Scene is launched. This is the core of the "enabled/disabled" feature.

*   **`ENABLED_FOR_AUTOLAUNCH`**
    *   **Description:** The user intends for this application to start automatically as part of the Scene's launch workflow.
    *   **Metadata Representation:** The application's object in the `applications` array has the property `autolaunch: true`.
    *   **UI Representation:** The toggle switch next to the application in the dashboard is in the "On" position.

*   **`DISABLED_FOR_AUTOLAUNCH`**
    *   **Description:** The user does not want this application to start automatically. The application remains installed and can be launched manually by the user from the Top Bar Menu.
    *   **Metadata Representation:** The application's object in the `applications` array has the property `autolaunch: false`.
    *   **UI Representation:** The toggle switch next to the application in the dashboard is in the "Off" position.

#### 2.3. Runtime State

This describes the real-time status of the application's process. This is a transient state managed by the GNOME Shell Extension, not persisted in configuration files.

*   **`RUNNING`**
    *   **Description:** The application process is currently active and has one or more open windows on a workspace.
    *   **Detection:** The GNOME Shell Extension detects the application's window and associates it with the active Scene.

*   **`STOPPED`**
    *   **Description:** The application process is not currently active.
    *   **Detection:** The GNOME Shell Extension does not detect any windows associated with this application for the active Scene.

### 3. State Transition Logic

*   **`UNINSTALLED` -> `PENDING_INSTALL`**
    *   **Trigger:** User adds an application to a `STOPPED` Scene and saves the configuration.
    *   **Action:** The `SceneManager` adds the application to `metadata.json` and `distrobox.ini`. The Scene remains `STOPPED`.

*   **`PENDING_INSTALL` -> `INSTALLED`**
    *   **Trigger:** The Scene is launched for the first time after the app was added, triggering a container `create` or `replace`.
    *   **Action:** `distrobox-assemble` installs the package. The application is now `INSTALLED`.

*   **`INSTALLED` -> `UNINSTALLED`**
    *   **Trigger:** User removes an application from a Scene's configuration.
    *   **Action:**
        1.  The `SceneManager` removes the application from `metadata.json` and `distrobox.ini`.
        2.  The `ContainerEngine` executes a package removal command (e.g., `apt remove`) inside the running container if the Scene is active ("on-the-fly" removal).
        3.  The Scene is marked as `UPDATING` to signify the change will be made permanent on the next restart.

*   **`ENABLED_FOR_AUTOLAUNCH` <-> `DISABLED_FOR_AUTOLAUNCH`**
    *   **Trigger:** User flips the toggle switch for an application in the Podium dashboard.
    *   **Action:** The `SceneManager` updates the `autolaunch` boolean for that application in the `metadata.json` file. This change takes effect on the next Scene launch and does not require a container rebuild.

*   **`STOPPED` (Runtime) -> `RUNNING` (Runtime)**
    *   **Trigger:**
        1.  The `SceneManager` launches the application as part of the auto-launch sequence.
        2.  The user manually launches the application from the Top Bar Menu.
    *   **Action:** The application process starts. The GNOME Shell Extension detects its window.

*   **`RUNNING` (Runtime) -> `STOPPED` (Runtime)**
    *   **Trigger:**
        1.  The user manually closes the application's window.
        2.  The `SceneManager` stops the Scene, which terminates all its processes.
    *   **Action:** The application process ends. The GNOME Shell Extension no longer detects its window.

### 4. Lifecycle Summary Table

| Metadata State | User Intent | Container State | Runtime State |
| :--- | :--- | :--- | :--- |
| **Not in Config** | User has not added the app. | Package is not installed. | Cannot be `RUNNING`. |
| **`autolaunch: true`** | App should start with the Scene. | Package must be `INSTALLED`. | Can be `RUNNING` or `STOPPED`. |
| **`autolaunch: false`** | App is available but should not start automatically. | Package must be `INSTALLED`. | Can be `RUNNING` (if launched manually) or `STOPPED`. |