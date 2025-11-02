# `spec/17-error-handling-strategy.md`

## Error Handling and Recovery Strategy

### 1. Overview

This document specifies the application's strategy for handling potential errors. The guiding principle is to "fail loudly" for critical, blocking issues while providing clear, actionable feedback to the user. The application will distinguish between **critical errors** that prevent a workflow from proceeding and **non-critical errors** that can be logged and reported without halting the user's interaction.

### 2. Critical Errors

Critical errors are those that make a core function of the application impossible to perform. They must be presented to the user in a **blocking modal dialog** (`Adw.MessageDialog`). The dialog must clearly explain the problem and, where possible, suggest a solution or provide a link to documentation.

#### 2.1. Prerequisite Failures (On Application Startup)

These errors are checked when the Podium application first launches. If any of these checks fail, the main dashboard window will not be shown, and a blocking dialog will be displayed instead.

*   **Error: Podman Service Not Running**
    *   **Detection:** The application fails to connect to the Podman REST API socket (`/run/user/<UID>/podman/podman.sock`).
    *   **Dialog Message:** "Podman Service Not Available. Podium requires the Podman service to manage containers. Please ensure it is running."
    *   **Action Button:** "How to Fix" (opens a help page explaining how to run `systemctl --user enable --now podman.socket`). "Quit" button.

*   **Error: Distrobox Not Found**
    *   **Detection:** The application fails to execute `distrobox --version`.
    *   **Dialog Message:** "Distrobox Not Found. Podium depends on Distrobox. Please ensure it is installed and available in your system's PATH."
    *   **Action Button:** "Quit."

*   **Error: Incompatible Distrobox Version**
    *   **Detection:** The version returned by `distrobox --version` is below the required minimum.
    *   **Dialog Message:** "Incompatible Distrobox Version. Podium requires Distrobox version X.X or newer. You have version Y.Y. Please update Distrobox to continue."
    *   **Action Button:** "Quit."

#### 2.2. Workflow Failures (During Operations)

These errors occur during a specific workflow (like creating or launching a Scene) and are displayed in a blocking dialog relevant to that operation.

*   **Error: Container Image Not Found**
    *   **Detection:** The `distrobox-assemble` command fails with an error indicating the specified image could not be pulled or found.
    *   **Scene State:** The Scene transitions to `ERROR`.
    *   **Dialog Message:** "Failed to Create Scene: Image Not Found. The container image 'ubuntu:24.04' could not be downloaded. Please check the image name and your internet connection." The full error log from `distrobox` will be available in an expandable "Details" section.
    *   **Action Button:** "OK." The user is returned to the dashboard, where the Scene is shown in an error state.

*   **Error: Package Installation Failed**
    *   **Detection:** A package manager command (`apt`, `flatpak`, etc.) run via `distrobox-enter` returns a non-zero exit code.
    *   **Scene State:** The Scene transitions to `ERROR` (if during creation) or the operation is reverted (if adding an app on-the-fly).
    *   **Dialog Message:** "Failed to Install Application. The package 'gimp' could not be installed in the container. Please check the package name and the container's configuration." The full error log will be available in the "Details" section.
    *   **Action Button:** "OK."

*   **Error: GNOME Extension Not Detected**
    *   **Detection:** The Main Application fails to get a response from its own D-Bus service, indicating the extension is not running or not installed.
    *   **Scene State:** The launch is aborted, and the Scene remains `STOPPED`.
    *   **Dialog Message:** "GNOME Extension Not Available. To launch and manage workspaces, the Podium companion extension must be installed and enabled."
    *   **Action Button:** "Install Extension" (opens GNOME Software or the extension's web page). "OK."

*   **Error: Configuration File Error**
    *   **Detection:** The `StateManager` fails to parse a `.ini` or `.json` file due to a syntax error or corruption.
    *   **Scene State:** The affected Scene is loaded into an `ERROR` state.
    *   **Dialog Message:** "Configuration Error. The file 'MyScene.ini' could not be read. It may be corrupted."
    *   **Action Button:** "Open File Location." "OK."

### 3. Non-Critical Errors

Non-critical errors are issues that do not prevent the core workflow from completing. They will be reported to the user via a non-blocking `Adw.Toast` notification within the main application window.

*   **Error: Individual Application Launch Failed**
    *   **Detection:** During a Scene launch, a `gtk-launch` command for a specific application fails, but others succeed.
    *   **Scene State:** The Scene's overall state still transitions to `RUNNING`.
    *   **Toast Message:** "Could not launch 'Firefox'. The application may not be installed correctly."

*   **Error: Resource Monitoring Failed**
    *   **Detection:** A periodic call to the Podman API for stats fails.
    *   **Behavior:** The CPU/RAM display in the dashboard temporarily shows "N/A." The application will retry on the next polling interval. No toast is shown unless the failure persists for a significant duration (e.g., > 30 seconds).

### 4. Logging Strategy

In addition to the user-facing dialogs and toasts, all errors, both critical and non-critical, must be logged to a file for debugging purposes.

*   **Responsibility:** The `Logging` component of the Core Logic Library.
*   **Log Location:** `~/.cache/podium/podium.log`.
*   **Log Content:** Each log entry must include a timestamp, the log level (`ERROR`, `WARN`), the component where the error occurred (e.g., `ContainerEngine`), and the full error message, including any captured output from subprocesses.
*   **UI Integration:** The "About Podium" dialog should include a "View Logs" button that opens this log file in the default text editor. This allows users to easily access and report detailed diagnostic information when filing a bug report.