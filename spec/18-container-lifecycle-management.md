# `spec/18-container-lifecycle-management.md`

## Container Lifecycle Management Specification

### 1. Overview

This document specifies how the **Podium** application manages the lifecycle of the underlying Distrobox/Podman containers associated with each Scene. The lifecycle consists of four primary operations: **Create**, **Start**, **Stop**, and **Delete**.

All of these operations are abstracted away from the main application logic and are handled exclusively by the `ContainerEngine` class. The `ContainerEngine` will use a combination of `distrobox` commands for high-level creation and the Podman REST API for direct, low-level state management.

### 2. Create

*   **Description:** The "Create" operation is responsible for building a new Podman container for a Scene for the first time, or for recreating an existing container to apply configuration changes.
*   **Trigger:**
    1.  When a user successfully saves a "New Scene" in the UI.
    2.  When a `STOPPED` Scene with pending changes (`UPDATING` state) is launched.
*   **Method:** The `ContainerEngine` will execute the `distrobox-assemble create` command.
    *   **For New Scenes:** `distrobox-assemble create --file <path_to_scene.ini>`
    *   **For Existing Scenes with Changes:** `distrobox-assemble create --file <path_to_scene.ini> --replace`
*   **Preconditions:**
    *   A valid `distrobox.ini` file for the Scene must exist.
*   **Postconditions (On Success):**
    *   A Podman container with a name matching the Scene name exists.
    *   The Scene's state transitions to `STOPPED` (if newly created) or `STARTING` (if it was launched with pending changes).
*   **Postconditions (On Failure):**
    *   The Scene's state transitions to `ERROR`.
    *   No container for the Scene should be left in a partially created state. The `--replace` flag handles cleanup of the old container if the new creation fails.

### 3. Start

*   **Description:** The "Start" operation ensures that a Scene's container is in a `running` state. This is a prerequisite for launching any applications within it.
*   **Trigger:** When a user initiates the "Launch Scene" workflow for a `STOPPED` Scene.
*   **Method:** The `ContainerEngine` will use the Podman REST API.
    1.  It will first query the container's state via `GET /containers/{id}/json`.
    2.  If the state is not `running`, it will execute a `POST /containers/{id}/start` API call.
*   **Preconditions:**
    *   The container for the Scene must already exist (have been "Created").
*   **Postconditions (On Success):**
    *   The container's state is `running`.
    *   The launch workflow proceeds to the next step (workspace preparation).
*   **Postconditions (On Failure):**
    *   The Scene's state transitions to `ERROR`.
    *   The launch workflow is aborted.

### 4. Stop

*   **Description:** The "Stop" operation gracefully stops a running container. This is part of the "Stop Scene" workflow.
*   **Trigger:**
    1.  When a user initiates the "Stop Scene" workflow.
    2.  Optionally, the application may have a feature to automatically stop idle containers after a certain period of inactivity.
*   **Method:** The `ContainerEngine` will use the Podman REST API.
    *   It will execute a `POST /containers/{id}/stop` API call.
*   **Preconditions:**
    *   The container must be in a `running` state.
*   **Postconditions (On Success):**
    *   The container's state is `exited`.
    *   The Scene's state transitions to `STOPPED`.
*   **Postconditions (On Failure):**
    *   The Scene's state transitions to `ERROR`.

### 5. Delete

*   **Description:** The "Delete" operation permanently removes a container from the system.
*   **Trigger:** When a user deletes a Scene from the Podium dashboard and explicitly checks the option to "Delete the container from Podman."
*   **Method:** The `ContainerEngine` will use the Podman REST API.
    1.  If the container is running, it must first be stopped via a `POST /containers/{id}/stop` call.
    2.  Once stopped, it will execute a `DELETE /containers/{id}` API call with the `force=true` parameter to ensure complete removal.
*   **Preconditions:**
    *   The container must exist.
*   **Postconditions (On Success):**
    *   The Podman container is permanently removed from the system.
    *   The associated Scene configuration is deleted from Podium.
*   **Postconditions (On Failure):**
    *   The user is shown an error dialog. The Scene's configuration in Podium is not deleted, allowing the user to retry the deletion.

### 6. Lifecycle State Diagram

```
                 +-------------------+
                 | (Does not Exist)  |
                 +-------------------+
                         |
             User creates Scene in UI
                         |
                         v
+----------+       +-----------+       +---------+
| CREATING |-----> |  STOPPED  | <---->| RUNNING |
+----------+       +-----------+       +---------+
      |                  ^                   |
      | Creation         | Stop              | Start
      | Fails            | Succeeds          | Succeeds
      |                  |                   |
      v                  |                   v
  +-------+          +-----------+       +----------+
  | ERROR | <------  | STOPPING  | <---- | UPDATING |
  +-------+          +-----------+       +----------+
      ^                  |                   ^
      | Any Operation    | Stop              | Config
      | Fails            | Initiated         | Changed
      |                  |                   |
      +------------------+-------------------+
```

*   **User-driven actions:** `Create`, `Start`, `Stop`, `Delete`.
*   **Application-driven transitions:** The transitions between states like `STARTING` -> `RUNNING` or `STOPPING` -> `STOPPED` are managed internally by the application upon successful completion of the underlying container operations.