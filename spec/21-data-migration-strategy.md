# `spec/21-data-migration-strategy.md`

## Data Migration Strategy

### 1. Overview

This document specifies the strategy for handling changes to the Podium application's configuration file formats across different versions. As new features are added, the structure of the `metadata.json` and `distrobox.ini` files will evolve. A robust data migration strategy is essential to ensure that users can update the application without losing their existing project configurations.

The migration process will be automated, version-aware, and executed on application startup by the `StateManager` in the Core Logic Library.

### 2. Core Principles

*   **Never Lose User Data:** The primary goal is to preserve all user-configured Plays, Scenes, and their settings during an upgrade.
*   **Automated and Transparent:** Migrations should run automatically in the background on the first launch after an upgrade. The user should not be required to perform any manual steps.
*   **Backward Compatibility:** The application must be able to read older versions of the configuration files and upgrade them to the current version.
*   **Idempotent Migrations:** A migration script should be safe to run multiple times on the same file without causing errors or corrupting data.
*   **Atomic Operations:** Migrations should be performed atomically where possible. A backup of the original file will be created before any modifications are made, and it will be restored if the migration process fails.

### 3. Versioning Scheme

Every configuration file managed by Podium must contain a version number.

*   **`metadata.json`:**
    *   This file will have a top-level key: `"format_version": "1.0"`.
    *   The version will be a semantic version string (e.g., "1.0", "1.1", "2.0").

*   **`distrobox.ini`:**
    *   Since the INI format does not have a standard metadata section, the version will be stored as a special comment in the file's header.
    *   Example: `# podium_format_version = 1.0`

This versioning allows the `StateManager` to quickly identify the format of each file and determine if a migration is needed.

### 4. Migration Workflow

This workflow is executed by the `StateManager` during application startup, before any other part of the app attempts to read the project configurations.

1.  **Discover Configuration Files:**
    *   The `StateManager` scans the configuration directory (e.g., `~/.config/podium/`) for all `metadata.json` and `distrobox.ini` files.

2.  **Check Version:**
    *   For each file pair (one `.ini` and one `.json` for a Scene), the `StateManager` reads its `format_version`.
    *   It compares the file's version to the application's current internal format version (a constant defined in the code, e.g., `CURRENT_FORMAT_VERSION = "1.1"`).

3.  **Execute Migration if Necessary:**
    *   If `file_version < CURRENT_FORMAT_VERSION`, a migration is required.
    *   The `StateManager` will execute a sequence of migration scripts to upgrade the file step-by-step. For example, to upgrade from "1.0" to "1.2", it will run `migrate_1_0_to_1_1()` and then `migrate_1_1_to_1_2()`.

4.  **Migration Process (for a single file):**
    *   **Step 4.1: Backup:** Create a backup of the original file (e.g., `MyScene.json.bak`).
    *   **Step 4.2: Read:** Load the contents of the old-version file into memory.
    *   **Step 4.3: Transform:** Apply the necessary transformations. This could involve:
        *   Renaming keys.
        *   Changing data structures (e.g., converting a simple string to an object).
        *   Adding new keys with default values.
        *   Moving data from the `.ini` file to the `.json` file or vice-versa.
    *   **Step 4.4: Update Version:** The `format_version` key in the in-memory data is updated to the new version.
    *   **Step 4.5: Write:** The new, transformed data is written back to the original file path, overwriting the old file.
    *   **Step 4.6: Cleanup:** On successful write, the backup file is deleted.

5.  **Handling Migration Failures:**
    *   If any step in the transformation or writing process fails, the operation is aborted.
    *   The original file is restored from the backup.
    *   A critical error is logged, and a "fail loudly" dialog is presented to the user, for example: "Failed to upgrade configuration for 'MyScene'. The application cannot start. Please report this issue."

### 5. Example Migration Scenario

*   **Current App Version:** `1.1`
*   **User's File Version:** `1.0` for `MyWebDev.json`.

*   **Change from v1.0 to v1.1:**
    *   In v1.0, the `pinned_workspace` was a simple integer.
    *   In v1.1, it was changed to a structured object to support multi-monitor pinning: `"workspace": { "mode": "static", "pinned_workspace": 2, "pinned_monitor": 0 }`.

*   **Migration Script `migrate_1_0_to_1_1(data)`:**
    1.  The script receives the parsed JSON data from the v1.0 file.
    2.  It checks if the `pinned_workspace` key exists.
    3.  If it exists, it creates a new `workspace` object:
        ```json
        "workspace": {
          "mode": "static",
          "pinned_workspace": data["pinned_workspace"],
          "pinned_monitor": 0  // Add the new key with a safe default
        }
        ```
    4.  It deletes the old `pinned_workspace` key from the top level.
    5.  It returns the transformed data object.

*   **Execution:**
    1.  The `StateManager` detects `MyWebDev.json` is v1.0.
    2.  It backs up the file.
    3.  It calls the `migrate_1_0_to_1_1` function with the file's data.
    4.  The function returns the new data structure.
    5.  The `StateManager` updates the `format_version` to "1.1" in the new data.
    6.  It writes the new data back to `MyWebDev.json`.
    7.  It deletes the backup file.

The user's pinned workspace setting has been successfully migrated to the new format without any data loss or manual intervention.