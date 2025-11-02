# `spec/16-config-synchronization-logic.md`

## Configuration Synchronization Logic

### 1. Overview

This document defines the formal algorithm for synchronizing the two configuration files that define a Scene: the `distrobox.ini` file and the `metadata.json` file. This logic is critical to allow users to manually edit the standard `.ini` file while ensuring that Podium's rich metadata remains consistent.

The synchronization process is owned by the `StateManager` in the Core Logic Library and is triggered on application startup and whenever a file change is detected.

### 2. The "Source of Truth" Policy

To resolve conflicts, a clear "source of truth" policy is established for different types of data:

1.  **For Container Definition (`image`, `init_hooks`, `volumes`, etc.):**
    *   **Source of Truth:** The `distrobox.ini` file.
    *   **Logic:** The application will **read** from this file to understand the container's structure. If the user edits this file manually, the application will detect the change and mark the Scene as `UPDATING` (pending restart) to apply the changes. The application **writes** to this file when the user makes changes in the UI.

2.  **For Application Package List (`additional_packages`):**
    *   **Source of Truth:** **Shared.** Both the `.ini` file and the `metadata.json` file's `applications` array contain this information. A reconciliation process is required.
    *   **Logic:** The `metadata.json` file is considered the master list of *managed* applications. The `.ini` file reflects the packages that need to be installed.

3.  **For Podium Metadata (`icon`, `workspace_pin`, `autolaunch` status, etc.):**
    *   **Source of Truth:** The `metadata.json` file.
    *   **Logic:** The application **reads and writes exclusively** to this file for all of its own settings. The `distrobox.ini` file has no knowledge of this data.

### 3. Synchronization Algorithm

The synchronization algorithm is executed for all Scenes when the Podium application starts, and is re-run for a specific Scene if a file-watcher detects a change in its `.ini` or `.json` file.

**For each Scene found on disk:**

1.  **Load Both Files:**
    *   Attempt to load and parse both `distrobox.ini` and `metadata.json` into memory.
    *   **If only one file exists:** The Scene is considered "orphaned" or "corrupted." It is loaded into the UI in an `ERROR` state with a message prompting the user to either delete it or attempt a repair (which would involve recreating the missing file with default values).

2.  **Reconcile Container Definition:**
    *   The application's internal representation of the Scene's container settings (image, hooks, etc.) is updated directly from the values read from `distrobox.ini`. This is a one-way sync: **.ini -> App State**.

3.  **Reconcile Application Package List (The Core of the Sync):**
    *   **Step 3.1: Get the two lists.**
        *   `ini_apps`: The list of packages from the `additional_packages` key in `distrobox.ini`.
        *   `meta_apps`: The list of application IDs from the `applications` array in `metadata.json`.
    *   **Step 3.2: Find apps added manually to `.ini`.**
        *   Iterate through `ini_apps`. For any app that is **not** in `meta_apps`, it means the user manually added it to the `.ini` file.
        *   **Action:** Create a new default entry for this app in the `metadata.json` `applications` array (e.g., with `autolaunch: true` and a guessed `source`). This is a **.ini -> .json** sync.
    *   **Step 3.3: Find apps removed manually from `.ini`.**
        *   Iterate through `meta_apps`. For any app that is **not** in `ini_apps`, it means the user manually removed it.
        *   **Action:** Remove the corresponding application object from the `metadata.json` `applications` array. This is a **.ini -> .json** sync.
    *   **Step 3.4: Find apps added via the UI.**
        *   This case is handled by the standard "Edit Scene" workflow, which writes to both files, keeping them in sync. This reconciliation step is primarily for handling external edits.

4.  **Reconcile Podium Metadata:**
    *   The application's internal representation of the Scene's metadata (icon, workspace pin, etc.) is updated directly from the values read from `metadata.json`. This is a one-way sync: **.json -> App State**.

5.  **Save Reconciled State:**
    *   After the in-memory reconciliation is complete, the `StateManager` writes the updated contents back to the `metadata.json` file. This ensures that any manual changes made to the `.ini` file are now reflected in the metadata.

6.  **Mark for Update:**
    *   The application compares the newly loaded state with the last known state of the Scene (if it was already running). If any core container definitions have changed (from the `.ini` file), the Scene is transitioned to the `UPDATING` state.

### 4. Example Scenario: User Manually Edits `distrobox.ini`

*   **Initial State:**
    *   `distrobox.ini`: `additional_packages = firefox, code`
    *   `metadata.json`: `applications: [ { "id": "firefox", ... }, { "id": "code", ... } ]`

*   **User Action:**
    *   The user opens `distrobox.ini` and changes it to `additional_packages = firefox, gimp`. They have replaced `code` with `gimp`.

*   **Synchronization Trigger:**
    *   The file-watcher detects the change and triggers the sync algorithm for this Scene.

*   **Execution:**
    1.  The app loads both files.
    2.  `ini_apps` is `['firefox', 'gimp']`.
    3.  `meta_apps` is `['firefox', 'code']`.
    4.  **Reconciliation (Step 3.2):** The app sees `gimp` is in `ini_apps` but not `meta_apps`.
        *   **Action:** It adds a new object `{ "id": "gimp", "source": "apt", "autolaunch": true }` to the `applications` array in `metadata.json`.
    5.  **Reconciliation (Step 3.3):** The app sees `code` is in `meta_apps` but not `ini_apps`.
        *   **Action:** It removes the object for `code` from the `applications` array in `metadata.json`.
    6.  **Save:** The updated `metadata.json` (now containing `firefox` and `gimp`) is written back to disk.
    7.  **Mark for Update:** The app detects a change in the package list and transitions the Scene to the `UPDATING` state. The UI now shows that `gimp` has been added and `code` has been removed, with a note that changes will be applied on the next restart.

### 5. Conclusion

This synchronization logic establishes the `distrobox.ini` file as the authoritative source for the container's build definition, which respects the user's ability to perform manual edits. By automatically reconciling the package list with the `metadata.json` file, Podium ensures that its own internal state and UI always reflect the desired reality, providing a robust and predictable user experience.