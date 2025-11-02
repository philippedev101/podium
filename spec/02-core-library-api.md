# `spec/02-core-library-api.md`

## Core Logic Library API Responsibilities

### 1. Overview

This document describes the responsibilities of the shared Python Core Logic Library. This library is the heart of the **Podium** application, containing all business logic, state management, and interaction with external systems. It is designed to be completely headless and independent of any user interface. Both the GTK Main Application (Dashboard) and the CLI will be thin wrappers around this core library.

The API will be exposed through a primary entry point class, likely named `PodiumManager`, which provides access to all sub-systems.

### 2. `PodiumManager` (Main Entry Point)

This class is the top-level interface for the entire library.

**Responsibilities:**
*   Initialize and hold instances of all other manager classes (`PlayManager`, `SceneManager`, `ContainerEngine`, etc.).
*   Provide a central event subscription service so that clients (like the GUI or CLI) can listen for state changes.
*   Orchestrate complex, multi-step operations that involve multiple sub-systems (e.g., the "Launch Scene" workflow, which involves the `SceneManager`, `ContainerEngine`, and `DbusService`).

### 3. `PlayManager`

This class is responsible for all operations related to the top-level "Play" organizational unit.

**Responsibilities:**
*   **CRUD Operations:**
    *   Create a new, empty Play.
    *   Read (retrieve) a list of all existing Plays or a single Play by its name.
    *   Update a Play's properties (e.g., rename it).
    *   Delete a Play (and handle the question of what to do with its child Scenes).
*   **Scene Management:**
    *   List all Scenes that belong to a specific Play.
    *   Handle the logic for reordering Scenes within a Play.

### 4. `SceneManager`

This class is responsible for all operations related to a "Scene," which is the core launchable unit.

**Responsibilities:**
*   **CRUD Operations:**
    *   Create a new Scene with a default configuration (e.g., base OS image).
    *   Read (retrieve) the full configuration of a specific Scene by its name.
    *   Update a Scene's configuration (e.g., add/remove apps, change icons, set environment variables).
    *   Delete a Scene.
*   **State Management:**
    *   Manage the lifecycle state of a Scene (`Stopped`, `Starting`, `Running`, `Error`, etc.).
    *   Keep track of "pending changes" that will be applied on the next container restart.
*   **Application Management:**
    *   Add an application to a Scene's configuration.
    *   Remove an application from a Scene's configuration.
    *   Toggle an application's "auto-launch" status for a Scene.
*   **Configuration Logic:**
    *   Implement the "clone" functionality by duplicating the configuration of an existing Scene to create a new one.
    *   Handle the import and export of Scene configurations to and from the custom JSON/YAML format.

### 5. `StateManager`

This class is the dedicated interface for all filesystem interactions. No other part of the core library should read or write files directly.

**Responsibilities:**
*   **File I/O:**
    *   Read and parse the `distrobox.ini` and `metadata.json` files for a given Scene.
    *   Write updated configurations back to the `distrobox.ini` and `metadata.json` files.
    *   Handle file creation, deletion, and renaming atomically to prevent data corruption.
*   **Synchronization:**
    *   Provide the logic for discovering Scenes on disk.
    *   Implement the algorithm for reconciling differences if a user has manually edited a configuration file.
*   **Data Migration:**
    *   Check the version number of configuration files and apply migration scripts to update them to the latest format.

### 6. `ContainerEngine`

This class is the abstraction layer for interacting with the container backend (Podman and Distrobox).

**Responsibilities:**
*   **Podman API Interface:**
    *   Communicate with the Podman REST API to perform actions like starting, stopping, and deleting containers.
    *   Query the Podman API for a container's status and resource usage (`stats`).
*   **Distrobox Command Interface:**
    *   Construct and execute `distrobox` commands for high-level operations.
    *   Execute `distrobox-assemble` to create or update containers based on the `.ini` file.
    *   Execute `distrobox-enter` to run commands inside a container (like installing an application).
    *   Execute `distrobox-export` to create `.desktop` launchers for applications inside a container.

### 7. `DbusService`

This class is responsible for hosting the D-Bus service that the GNOME Shell Extension will communicate with.

**Responsibilities:**
*   **Service Initialization:**
    *   Register the application's unique D-Bus service name (e.g., `io.github.yourname.Podium`).
    *   Expose the D-Bus object at a specific path (e.g., `/io/github/yourname/Podium`).
*   **Method Exposure:**
    *   Define and implement all the D-Bus methods that the GNOME extension can call (e.g., `GetPlays`, `LaunchScene`). These methods will, in turn, call the logic in other manager classes.
*   **Signal Emission:**
    *   Listen for events from the `PodiumManager` (e.g., "Scene status changed").
    *   Emit corresponding D-Bus signals that the GNOME Shell Extension can subscribe to, ensuring the desktop UI is always in sync with the application's state.