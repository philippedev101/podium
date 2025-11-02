# `spec/26-logging-responsibilities.md`

## Logging Responsibilities

### 1. Overview

This document lists the responsibilities for the logging strategy of the **Podium** application. A structured and consistent logging approach is essential for debugging, providing user support, and understanding the application's behavior. The logging system must be unified, configurable, and accessible to both the developers and the end-users.

The Core Logic Library will be responsible for providing a central logging facility that both the Main Application and the CLI can use.

### 2. Core Principles

*   **Structured Logging:** Log messages should be structured and contain context, not just simple print statements.
*   **Centralized Control:** The Core Logic Library provides a single logging instance that other components use.
*   **User Accessibility:** Logs must be stored in a predictable, user-accessible location to facilitate bug reporting.
*   **Separation of Concerns:** The Core Logic Library emits log messages; the top-level application (GUI or CLI) is responsible for deciding *where* those messages go (to a file, to the console, etc.).

### 3. Log Levels

The application will use standard semantic log levels to categorize the importance of messages.

*   **`DEBUG`**
    *   **Purpose:** Highly detailed diagnostic information for developers.
    *   **Examples:** "Calling D-Bus method GetPlays", "Parsing config file /path/to/file.ini", "Podman API response received".
    *   **Default State:** Disabled in production builds.

*   **`INFO`**
    *   **Purpose:** High-level messages that track the normal flow of the application.
    *   **Examples:** "Application starting up", "Scene 'MyWebApp' launched successfully", "Configuration saved".
    *   **Default State:** Enabled.

*   **`WARNING`**
    *   **Purpose:** To report unexpected events or non-critical errors that do not prevent the current operation from continuing.
    *   **Examples:** "Could not find custom icon file, falling back to default", "Configuration key 'xyz' is deprecated".
    *   **Default State:** Enabled.

*   **`ERROR`**
    *   **Purpose:** To report serious errors that have caused the current operation to fail but do not crash the application.
    *   **Examples:** "Failed to create container: image not found", "Could not connect to D-Bus service", "Permission denied when writing config file".
    *   **Default State:** Enabled.

*   **`CRITICAL`**
    *   **Purpose:** To report severe errors that are about to cause the application to terminate.
    *   **Examples:** "Failed to initialize GTK", "Unrecoverable database corruption".
    *   **Default State:** Enabled.

### 4. Logging Implementation

*   **Responsibility:** The Core Logic Library will use Python's standard `logging` module to provide a configurable logger instance.
*   **Logger Name:** The root logger for the application will be named `podium`. Child loggers can be used for specific components (e.g., `podium.core`, `podium.container_engine`).
*   **Log Message Format:**
    *   **Responsibility:** To ensure all log messages are structured and consistent.
    *   **Format:** Each log entry must be formatted to include:
        1.  Timestamp (ISO 8601 format).
        2.  Log Level (`DEBUG`, `INFO`, `ERROR`, etc.).
        3.  Logger Name (the component that generated the message).
        4.  The log message itself.
    *   **Example:** `2025-10-27T10:30:05Z [ERROR] [podium.container_engine]: Failed to start container 'MyWebApp': No such container.`

### 5. Log Output and Storage

The final destination of the log messages is configured by the entry-point application (either the GUI or the CLI).

*   **File Logging (Default for GUI):**
    *   **Responsibility:** To persistently store logs for debugging and user support.
    *   **Location:** `~/.cache/podium/podium.log`.
    *   **Rotation:** The log file will be rotated to prevent it from growing indefinitely. A new log file will be created for each application session, or the log file will be rotated once it reaches a certain size (e.g., 5 MB), keeping a history of the last 3-5 log files.
    *   **UI Access:** The "About Podium" dialog in the main GUI application will contain a "View Logs" button that opens the log file's directory in the default file manager.

*   **Console Logging (Default for CLI):**
    *   **Responsibility:** To provide immediate feedback to the user when running the application from the command line.
    *   **Behavior:** By default, the CLI will print log messages of level `INFO` and above to the standard error stream. A `--verbose` or `-v` flag will lower the logging level to `DEBUG`. A `--quiet` or `-q` flag will raise the level to `ERROR` and above.

*   **In-App Log Viewer (Optional):**
    *   **Responsibility:** The main GUI dashboard may include an optional, expandable "Log Viewer" panel.
    *   **Behavior:** This viewer will display a live stream of log messages generated during the current session, which can be useful for diagnosing issues without needing to open the log file.

### 6. GNOME Shell Extension Logging

*   **Responsibility:** The GNOME Shell Extension cannot use the Python logging framework. It will use the standard GJS logging mechanism.
*   **Command:** `log('message')` or `console.log('message')`.
*   **Output:** The extension's log messages will be written to the system's journal.
*   **Viewing Logs:** Logs for the extension can be viewed by running the command: `journalctl -f -o cat /usr/bin/gnome-shell`.
*   **Log Prefix:** All log messages from the extension must be prefixed with a unique identifier (e.g., `[Podium Extension]`) to make them easy to filter and identify in the system journal.