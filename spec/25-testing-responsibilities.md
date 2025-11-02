# `spec/25-testing-responsibilities.md`

## Testing Responsibilities

### 1. Overview

This document lists the responsibilities for the testing strategy of the **Podium** application. A multi-layered testing approach is essential to ensure the application is robust, reliable, and maintainable. The strategy is divided into three primary layers: **Unit Tests**, **Integration Tests**, and **End-to-End (E2E) / Manual Tests**.

### 2. Layer 1: Unit Tests

*   **Scope:** The Core Logic Library.
*   **Responsibility:** To verify the correctness of individual functions and classes in complete isolation from external systems like D-Bus, Podman, and the filesystem.
*   **Implementation:**
    *   **Framework:** `pytest` for Python.
    *   **Technique:** Heavy use of **mocking and dependency injection**. For example, when testing the `SceneManager`, the `StateManager` and `ContainerEngine` dependencies will be replaced with mock objects that simulate their behavior without touching the disk or running real commands.
*   **Key Areas to be Unit Tested:**
    *   **`StateManager`:** Test the logic for parsing `.ini` and `.json` files with various valid and malformed inputs. Test the data migration scripts.
    *   **`SceneManager`:** Test the logic for creating, updating, and deleting Scene configurations in memory. Test the state machine transitions (e.g., does calling `start()` on a `STOPPED` scene correctly change its state to `STARTING`?).
    *   **Configuration Synchronization:** Test the reconciliation algorithm with various out-of-sync file scenarios to ensure it correctly merges the data.

### 3. Layer 2: Integration Tests

*   **Scope:** The interfaces between the application's components and with external services.
*   **Responsibility:** To verify that the different parts of the system can communicate with each other correctly. These tests are allowed to interact with real (but controlled) external systems.
*   **Implementation:**
    *   **Framework:** `pytest` combined with helper scripts.
    *   **Environment:** These tests will run in a dedicated, isolated environment, likely within a container itself, that has `podman` and `dbus` available.

*   **Key Areas to be Integration Tested:**
    *   **Core Library <> Filesystem:** Tests that write real configuration files to a temporary directory and verify that the `StateManager` can read and parse them correctly.
    *   **Core Library <> Container Engine:**
        *   **Podman API:** Tests that use the `ContainerEngine` to make real API calls to a running Podman service to create, start, stop, and delete a dummy container. This verifies that the API communication and JSON parsing are correct.
        *   **Distrobox CLI:** Tests that execute real `distrobox` commands (e.g., `distrobox-assemble` on a sample `.ini` file) and verify their exit codes and that the expected container is created.
    *   **Main App <> GNOME Extension (D-Bus API):**
        *   **Responsibility:** To test the D-Bus contract.
        *   **Implementation:** A test script will launch the Main Application to host its D-Bus service. A separate client script (simulating the extension) will then connect to that service, call its methods (e.g., `LaunchScene`), and listen for its signals (e.g., `SceneStatusChanged`). This verifies that the data types, method names, and signal emissions are all correct.

### 4. Layer 3: End-to-End (E2E) and Manual Tests

*   **Scope:** The entire application, from the user's perspective.
*   **Responsibility:** To verify that complete user workflows function as expected in a real desktop environment.
*   **Implementation:**
    *   This will primarily be a **manual testing checklist** that is executed before every release.
    *   Automated E2E testing for desktop applications (simulating clicks, etc.) is complex and will be considered a future goal, not a requirement for the initial version.

*   **Manual Testing Checklist (Key Workflows):**
    1.  **First-Run Experience:**
        *   Install the application via Flatpak.
        *   Launch for the first time. Verify that prerequisite checks (Podman, Distrobox) work.
    2.  **Full Scene Lifecycle:**
        *   Create a new Scene via the UI.
        *   Verify the configuration files are created correctly.
        *   Launch the Scene. Verify the workspace is switched, the top bar updates, and the applications open.
        *   Stop the Scene. Verify the applications close and the status returns to `Stopped`.
        *   Delete the Scene. Verify all files and the container are cleaned up.
    3.  **GNOME Extension Integration:**
        *   Launch a Scene from the Top Bar Menu.
        *   Stop a Scene from the Top Bar Menu.
        *   Use the Quick Switcher keyboard shortcut to open the switcher and launch a Scene.
    4.  **Error Condition Testing:**
        *   Attempt to create a Scene with an invalid container image and verify the error dialog is correct.
        *   Disable the companion GNOME extension and verify the application enters its "graceful degradation" mode.
        *   Stop the `podman.socket` service and verify the application shows the correct startup error.

### 5. Code Quality and Static Analysis

*   **Responsibility:** To maintain a high level of code quality and catch common errors before testing.
*   **Implementation:** The build process will include automated static analysis tools.
    *   **Linter:** A tool like `flake8` or `ruff` will be used to enforce a consistent code style for all Python code.
    *   **Type Checker:** A tool like `mypy` will be used to check for type errors in the Python code, improving reliability.