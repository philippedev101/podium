# `spec/10-container-engine-interface.md`

## Container Engine Interface Specification

### 1. Overview

This document specifies how the **Podium** application interfaces with the underlying container engine, **Podman**. To ensure a robust, responsive, and maintainable architecture, all interactions with the container engine will be performed via the **Podman REST API**, not by executing `podman` commands as subprocesses.

The `ContainerEngine` class within the Core Logic Library is solely responsible for encapsulating all API communication. This approach provides a stable, structured interface and decouples Podium from the specific command-line syntax of the Podman tool.

### 2. Connection and Prerequisites

*   **API Endpoint:** The application will connect to the Podman REST service via its standard Unix socket. The default socket path is typically `/run/user/<UID>/podman/podman.sock`.
*   **Dependency:** The application requires the `podman.socket` user service to be enabled and running on the host system. The application's onboarding or dependency check must guide the user to enable this service if it's not active (e.g., by running `systemctl --user enable --now podman.socket`).
*   **API Versioning:** The application will target a specific, stable version of the Podman API (e.g., v4.x) to ensure compatibility. It should be designed to handle API version negotiation or gracefully degrade if an incompatible version is detected.

### 3. Required Interactions and API Endpoints

The `ContainerEngine` class must implement methods that map to the following responsibilities, using the specified REST API endpoints.

#### 3.1. Container Lifecycle Management

*   **Responsibility:** To start a container.
    *   **Method:** `start_container(container_name)`
    *   **API Endpoint:** `POST /containers/{id}/start`
    *   **Usage:** Called by the `SceneManager` at the beginning of the "Launch Scene" workflow. The application will use the Scene's unique name as the container identifier.

*   **Responsibility:** To stop a container.
    *   **Method:** `stop_container(container_name)`
    *   **API Endpoint:** `POST /containers/{id}/stop`
    *   **Usage:** Called by the `SceneManager` during the "Stop Scene" workflow. The application should specify a short timeout (e.g., 10 seconds) to ensure a graceful shutdown.

*   **Responsibility:** To delete a container.
    *   **Method:** `delete_container(container_name)`
    *   **API Endpoint:** `DELETE /containers/{id}`
    *   **Usage:** Called when a user deletes a Scene and opts to also remove the associated container. The request should include the `force=true` parameter to ensure deletion even if the container is stopped incorrectly.

#### 3.2. Container State and Resource Monitoring

*   **Responsibility:** To check if a container exists.
    *   **Method:** `container_exists(container_name)`
    *   **API Endpoint:** `GET /containers/{id}/json`
    *   **Usage:** Used to determine if a Scene's container needs to be created for the first time. A `404 Not Found` response indicates the container does not exist.

*   **Responsibility:** To get the detailed state of a container.
    *   **Method:** `get_container_status(container_name)`
    *   **API Endpoint:** `GET /containers/{id}/json`
    *   **Usage:** To fetch the container's status (e.g., `created`, `running`, `exited`), which maps directly to the Scene's lifecycle state.

*   **Responsibility:** To query real-time resource usage.
    *   **Method:** `get_container_stats(container_name)`
    *   **API Endpoint:** `GET /containers/{id}/stats`
    *   **Usage:** To provide data for the resource monitoring display in the UI. The request will be made with the `stream=false` parameter, and the application will poll this endpoint at a user-configurable interval (e.g., every 3-5 seconds) for any `RUNNING` Scenes.

*   **Responsibility:** To list all containers managed by Podium.
    *   **Method:** `list_managed_containers()`
    *   **API Endpoint:** `GET /containers/json`
    *   **Usage:** To discover and re-import "orphaned" containers that may exist but are not tracked in the application's configuration files. The request should be filtered by a label (e.g., `managed-by=podium`) that the application applies to all containers it creates.

#### 3.3. Executing Commands Inside a Container

*   **Responsibility:** To run a command inside a running container.
    *   **Method:** `exec_in_container(container_name, command)`
    *   **API Endpoints:**
        1.  `POST /containers/{id}/exec` (to create an exec instance)
        2.  `POST /exec/{id}/start` (to run the instance and get output)
    *   **Usage:** This is a critical function used for dynamically installing or removing applications within a Scene's container (e.g., running `apt install -y <package>`). The command must be executed non-interactively. The method must be able to capture the command's standard output, standard error, and exit code to determine success or failure.

### 4. Data Models and Parsing

*   **Responsibility:** The `ContainerEngine` class is responsible for parsing the JSON responses from the Podman REST API.
*   **Implementation:** It will use Python dataclasses or similar structures to represent the key fields from the API responses (e.g., a `PodmanContainer` class with `id`, `name`, and `state` attributes; a `ContainerStats` class with `cpu_percent` and `mem_usage` attributes). This ensures that the rest of the application interacts with clean, well-defined objects rather than raw JSON dictionaries.

### 5. Error Handling

*   **Responsibility:** The `ContainerEngine` class must gracefully handle all potential API and network errors.
*   **Implementation:**
    *   It must handle HTTP error codes (e.g., `404 Not Found`, `409 Conflict`, `500 Server Error`) and translate them into specific, application-level exceptions (e.g., `ContainerNotFound`, `ContainerAlreadyRunning`).
    *   It must handle connection errors if the Podman socket is not available, providing a clear error (`PodmanServiceUnavailable`) that the UI can use to guide the user.