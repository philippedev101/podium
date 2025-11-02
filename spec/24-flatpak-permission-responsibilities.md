# `spec/24-flatpak-permission-responsibilities.md`

## Flatpak Manifest and Permission Responsibilities

### 1. Overview

This document lists the responsibilities of the **Flatpak** package for the **Podium** application. As a modern GNOME application, Flatpak is the primary and recommended distribution method. The manifest must be carefully constructed to grant the application just enough permission to function correctly without compromising the security benefits of the sandbox.

This specification defines the required permissions ("sandbox holes") and provides a rationale for each one. The Flatpak manifest file will be named, for example, `io.github.yourname.Podium.yaml`.

### 2. Runtime and SDK

*   **Runtime:** `org.gnome.Platform`
    *   **Responsibility:** To provide the core set of libraries and services that a modern GNOME application expects, including GTK 4, Libadwaita, and system themes.
*   **SDK:** `org.gnome.Sdk`
    *   **Responsibility:** To provide the development environment (compilers, headers, build tools) needed to build the application and its dependencies within the Flatpak sandbox.

### 3. Filesystem Permissions

These permissions define what parts of the host filesystem the sandboxed application can access.

*   **`--filesystem=xdg-config/podium:create`**
    *   **Responsibility:** To allow the application to create and manage its own configuration files (`distrobox.ini`, `metadata.json`, etc.) in a standard, sandboxed location (`~/.var/app/io.github.yourname.Podium/config/podium/`).
    *   **Rationale:** This is the standard, most secure way to handle application configuration. The `:create` suffix ensures the directory is created on first run.

*   **`--filesystem=xdg-cache/podium:create`**
    *   **Responsibility:** To allow the application to store cache data, such as logs (`podium.log`).
    *   **Rationale:** Standard practice for non-essential, temporary data.

*   **`--filesystem=home` (with caution)** or `--filesystem=xdg-run/podman`
    *   **Responsibility:** **This is the most critical and sensitive permission.** The application needs to be able to communicate with the Podman service running on the host. The standard way to do this is via the Podman socket located at `/run/user/<UID>/podman/podman.sock`.
    *   **Implementation Choice A (Most Secure):** `--filesystem=xdg-run/podman` grants read-write access *only* to the Podman socket directory. This is the principle of least privilege.
    *   **Implementation Choice B (Less Secure):** `--filesystem=home` is a broader permission that might be needed if the application needs to access user-defined project folders located anywhere in their home directory. If this is used, it should be marked as `:ro` (read-only) if possible, but the need to create `.desktop` files may prevent this. The exact requirement here needs careful consideration to minimize the attack surface.

*   **`--filesystem=~/.local/share/applications`**
    *   **Responsibility:** To allow the application to create and manage the `.desktop` launcher files for the applications it exports from containers.
    *   **Rationale:** This is essential for the `distrobox-export` functionality to integrate with the host's application menu.

### 4. D-Bus Permissions

These permissions define which services on the host's D-Bus the sandboxed application can communicate with.

*   **`--talk-name=io.github.yourname.Podium.Extension`**
    *   **Responsibility:** To allow the main application to communicate with its own companion GNOME Shell Extension.
    *   **Rationale:** This is the core of the two-part application architecture. The name must exactly match the D-Bus service name provided by the extension.

*   **`--own-name=io.github.yourname.Podium`**
    *   **Responsibility:** To allow the main application to own its own D-Bus name, so that the extension or other tools can discover and communicate with it.
    *   **Rationale:** Essential for bidirectional communication and service discovery.

*   **`--system-talk-name=org.freedesktop.podman` (if needed)**
    *   **Responsibility:** If interacting with a system-level (rootful) Podman service, this permission would be required.
    *   **Rationale:** For the default user-level (rootless) Podman, this is **not** required, as communication happens via the Unix socket, not the system D-Bus. This permission should be avoided unless absolutely necessary.

### 5. Device and Socket Permissions

*   **`--socket=fallback-x11`**
    *   **Responsibility:** To allow the application's GUI to be displayed on systems that are still using the X11 display server.
    *   **Rationale:** Provides backward compatibility.

*   **`--socket=wayland`**
    *   **Responsibility:** To allow the application's GUI to be displayed on modern Wayland-based systems.
    *   **Rationale:** The primary display server target for modern GNOME.

*   **`--share=network`**
    *   **Responsibility:** To allow the application to access the internet.
    *   **Rationale:** Required for the "App Store" feature to download the manifest of available applications.

### 6. Command Execution

*   **Responsibility:** The Flatpak manifest must bundle the `distrobox` executable and its dependencies within the sandbox, or it must have a way to call the host's `distrobox`.
*   **Implementation Choice A (Bundling - Most Robust):** The `build-commands` section of the Flatpak manifest will include steps to download and install `distrobox` and `podman` inside the sandbox. This ensures a compatible version is always available.
*   **Implementation Choice B (Host Passthrough - Simpler but Brittle):** Use `flatpak-spawn --host` to execute the `distrobox` and `podman` commands on the host system. This requires the `--allow=devel` permission, which is generally discouraged for production applications as it provides a broad sandbox escape. **Choice A is strongly preferred.**

### 7. Example Manifest Snippet (`finish-args`)

```yaml
finish-args:
  # Sockets for display and network
  - "--socket=wayland"
  - "--socket=fallback-x11"
  - "--share=network"

  # Filesystem access for Podman socket and launchers
  - "--filesystem=xdg-run/podman"
  - "--filesystem=~/.local/share/applications"

  # Configuration and cache
  - "--filesystem=xdg-config/podium:create"
  - "--filesystem=xdg-cache/podium:create"
  
  # D-Bus for communication with extension
  - "--own-name=io.github.yourname.Podium"
  - "--talk-name=io.github.yourname.Podium.Extension"
```