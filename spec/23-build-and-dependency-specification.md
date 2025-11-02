# `spec/23-build-and-dependency-specification.md`

## Build System and Dependency Specification

### 1. Overview

This document defines the build system and lists all essential dependencies required to build, run, and develop the **Podium** application. The project will use the **Meson Build System**, as it is the standard and recommended build system for modern GNOME applications.

This specification is divided into three sections: development dependencies (required to build the project from source), runtime dependencies (required for the application to run), and GNOME Shell Extension dependencies.

### 2. Build System

*   **System:** **Meson**
*   **Configuration File:** `meson.build`
*   **Rationale:**
    *   **GNOME Ecosystem Standard:** Meson is the official build system for GNOME itself and is used by the vast majority of modern GTK and GNOME Circle applications.
    *   **Simplicity and Speed:** Meson provides a simple, declarative syntax and is significantly faster than older systems like Autotools.
    *   **Excellent Integration:** It has built-in modules for handling GObject Introspection, GSettings schemas, `.desktop` files, and other common GNOME development tasks, which greatly simplifies the build process.

### 3. Main Application Dependencies (Python/GTK)

#### 3.1. Development Dependencies

These packages are required on a developer's machine to build the application from source. They include compilers, headers, and build tools.

**On Debian/Ubuntu-based systems, these can be installed with:**
```bash
sudo apt install build-essential meson python3-dev python3-pip \
                 libadwaita-1-dev libgtk-4-dev pygobject-devel \
                 desktop-file-utils appstream-util
```

*   **`build-essential`:** Provides the C compiler and `make`, necessary for building Python native extensions and other system components.
*   **`meson`:** The build system itself.
*   **`python3-dev`, `python3-pip`:** Python headers and package installer, required for building and installing Python dependencies.
*   **`libadwaita-1-dev`:** Header files for Libadwaita, the GNOME UI library.
*   **`libgtk-4-dev`:** Header files for the GTK 4 toolkit.
*   **`pygobject-devel`:** (May be named differently on some distros) Provides the development files for GObject Introspection bindings.
*   **`desktop-file-utils`:** Provides tools like `desktop-file-validate` to check the correctness of the `.desktop` file during the build process.
*   **`appstream-util`:** Provides tools to validate the AppStream metadata file, which is required for integration with software centers like GNOME Software.

#### 3.2. Runtime Dependencies

These packages are required for a user to run the Podium application. They will be listed as dependencies in the packaging manifests (Flatpak, PPA).

*   **`python3`:** The Python interpreter.
*   **`python3-gobject` (or `gir1.2-gtk-4.0`):** The core Python bindings for GObject, GLib, and GTK.
*   **`python3-psutil` (or similar):** A Python library to query process information, potentially used for resource monitoring as a fallback if the Podman API is slow.
*   **`python3-requests` (or similar):`** A library for making HTTP requests to the Podman REST API.
*   **`pygit2`:** The Python bindings for `libgit2`, used for the Git integration feature.
*   **`python3-yaml`:** The library used for parsing and generating the YAML files for the import/export feature.
*   **`podman`:** The container engine. The application will have a minimum required version.
*   **`distrobox`:** The high-level container management tool. The application will have a minimum required version.

### 4. GNOME Shell Extension Dependencies (GJS)

The GNOME Shell Extension has no external runtime dependencies, as it runs directly inside the GNOME Shell process and uses the APIs provided by it.

#### 4.1. Development Dependencies (for the Extension)

These are tools that are helpful for developing the extension.

*   **`gnome-shell-extensions-tool`:** (Usually part of `gnome-shell-extensions`) A command-line tool for creating and managing extensions.
*   **`dbus-run-session`:** A tool for running tests in a nested D-Bus session, which is useful for debugging the D-Bus communication between the app and the extension.
*   **`d-feet`:** A graphical D-Bus debugger, essential for inspecting the D-Bus services and signals.

The Meson build file will be configured to handle the installation of the GJS extension files into the correct user or system directory (`~/.local/share/gnome-shell/extensions/` or `/usr/share/gnome-shell/extensions/`).