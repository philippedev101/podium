# Podium

![Podium Dashboard](screenshots/dashboard.png)

Podium is a desktop application for GNOME that allows you to save and launch entire desktop configurations as isolated environments. It addresses the challenge of mixing different work contexts—like professional projects, personal hobbies, and leisure—by using the power of Distrobox and Podman to create completely separate "Scenes." Instead of just organizing windows across virtual desktops, Podium launches a dedicated, containerized set of applications for each context, ensuring your tools, settings, and logins for one Scene never interfere with another.

## The Problem Podium Solves

Theo from t3.gg recently published a video describing the UX nightmare of working on multiple projects in parallel — especially with agentic AI coding tools that encourage you to run several long-running tasks at once:

[![Agentic Coding Has A HUGE Problem](https://img.youtube.com/vi/YVq28OTPCKw/maxresdefault.jpg)](https://www.youtube.com/watch?v=YVq28OTPCKw)

His pain points hit close to home:

- **Which terminal am I in?** When you have multiple projects running, there's no clear way to know which terminal belongs to which project.
- **Port and cookie collisions:** Multiple `localhost` dev servers share cookies and storage, breaking Auth and sessions across projects.
- **Context switching across apps:** Your terminal, editor, and browser are separate apps with no concept of "this group belongs to Project A." Switching between projects means hunting through tabs and windows.
- **Notification noise:** A *ding* from Project B pulls you out of Project A, and now you've lost your place in both.

His dream: *"A very simple set of desktops that have their own logical, consistent behaviors such that I could easily go between them."* — ideally, each one feeling like a separate computer.

**That's exactly what Podium does.** Each Scene runs in its own container with its own app profiles, dependencies, cookies, and settings. When you launch a Scene, Podium switches to a dedicated GNOME workspace and opens all your configured applications — fully isolated from everything else. Your work browser doesn't have your personal history. Your hobby project's Node version doesn't conflict with your day job's. And when you're done, you stop the Scene and it all goes away cleanly.

Theo's conclusion pointed toward Niri (a scrolling tiling WM) for better window management. Podium takes a different approach: rather than just rearranging windows, it isolates the actual *environments* underneath them.

## Features & Concepts

### Features

*   **Deep GNOME Shell Integration:** Podium feels native to GNOME. It provides a top bar indicator to show your active Scene, a popup menu for quick launching, and a `Super+P` quick switcher to navigate between your environments.
*   **Full Context Isolation:** Each Scene runs in its own container, meaning applications have their own separate settings, profiles, and dependencies. Your work browser won't have your personal history, and your hobby project's tools won't conflict with your day job's.
*   **One-Click Desktop Launching:** Define a Scene once with all the applications you need. Launching the Scene automatically prepares the workspace and opens all your chosen applications, getting you into a productive state instantly.
*   **Graphical Management Dashboard:** A clean, modern dashboard allows you to create, configure, and manage all your Plays and Scenes without touching the command line.
*   **Automatic Workspace Management:** Podium integrates with GNOME's workspaces, automatically naming them and switching to the correct one when you launch a Scene.
*   **CLI for Power Users:** A full-featured command-line interface is available for scripting and advanced management.

### The "Plays & Scenes" Concept

Podium organizes your work using two simple concepts:

*   **A Play:** A Play is a top-level category for a major area of your life. It's a way to group related tasks.
    *   *Examples:* "Work," "University," "Personal Projects," "Leisure Time."
*   **A Scene:** A Scene is the actual launchable environment. It's a specific set of applications and settings you need for a particular task *within* a Play.
    *   *Examples inside the "Work" Play:* a "Backend Development" Scene (code editor, terminal, database client), a "Meetings" Scene (calendar, video call app).
    *   *Examples inside the "Leisure Time" Play:* a "Gaming" Scene, a "Content Creation" Scene.

You "launch a Scene" from a "Play" to bring it onto your desktop "Podium."

### Why Use Container Isolation?

By running each Scene in its own container, Podium provides benefits that are impossible to achieve with simple virtual desktops:

*   **No Dependency Conflicts:** Install a specific version of Node.js for one project without breaking another.
*   **Clean Host System:** All software for a Scene is installed inside its container. When you delete the Scene, the software is gone completely, leaving your main OS pristine.
*   **Perfectly Separated Profiles:** Your work Firefox is logged into your work accounts. Your leisure Firefox is logged into your personal accounts. They never mix.

### How It Works

Podium uses a two-part architecture for deep and stable integration with the GNOME desktop.

```
┌─────────────────────┐     D-Bus      ┌──────────────────────┐
│  GNOME Shell        │◄──────────────►│  Podium App          │
│  Extension          │                │  (GTK4 Dashboard     │
│  • Top bar indicator│                │   + Core Library)    │
│  • Quick switcher   │                │                      │
│  • Workspace mgmt   │                │  CLI (podium-cli)    │
└─────────────────────┘                └──────────┬───────────┘
                                                  │
                                        Podman REST API
                                        + Distrobox CLI
                                                  │
                                       ┌──────────▼───────────┐
                                       │  Containers          │
                                       │  • Scene A (Firefox, │
                                       │    VS Code, Terminal) │
                                       │  • Scene B (GIMP,    │
                                       │    Inkscape)          │
                                       └──────────────────────┘
```

## Installation & Setup

### Prerequisites

Before installing Podium, you must have the following software installed and configured on your system (Ubuntu 24.04 or another modern GNOME-based distribution):

1.  **Podman:** The container engine.
2.  **Distrobox:** The tool used to create and manage the containers.

Ensure the Podman user service is enabled and running:
```bash
systemctl --user enable --now podman.socket
```

### Installation Methods

#### Recommended: Flatpak

*(This is a placeholder. Once the application is on Flathub, these instructions will be valid.)*
```bash
flatpak install flathub io.github.yourname.Podium
flatpak run io.github.yourname.Podium
```

#### Alternative: PPA for Ubuntu

*(This is a placeholder. A PPA will be made available in the future.)*
```bash
sudo add-apt-repository ppa:yourname/podium
sudo apt update
sudo apt install podium
```

### Post-Installation: Enabling the GNOME Extension

For deep integration with the desktop (top bar menu, workspace control), you **must** enable the companion GNOME Shell Extension. The main Podium application will guide you through this process on first launch.

## Usage

### Quick Start: Creating Your First Scene

1.  Launch the **Podium** application from your app menu.
2.  In the main dashboard, click the **"New Scene"** button.
3.  Give your Scene a name (e.g., "My First Scene").
4.  In the "Applications" tab, select a few apps to install, like "Firefox" and "GNOME Text Editor."
5.  Click **"Save"**. Podium will create the container in the background.
6.  Once the Scene appears in the sidebar with a "Stopped" status, select it and click the **"Start"** button.
7.  Podium will automatically switch to a new workspace and launch Firefox and the Text Editor for you. You are now running your first Scene!

### The Podium Dashboard

The main application window is your central hub for managing everything.

*   **Sidebar (Left):** Lists all your Plays and the Scenes within them. Select a Scene here to see its details.
*   **Main Content Area (Right):** Shows the status, resource usage, and configured applications for the selected Scene. This is where you will find the "Start," "Stop," and "Edit" buttons.
*   **Header Bar (Top):** Contains the global "New Scene" and "New Play" buttons.

### Using the GNOME Extension

The extension provides quick access to your Scenes without opening the dashboard.

*   **Top Bar Indicator:** Look for the Podium icon in your top bar. It displays the name of the currently running Scene. Click it to open the main menu.
*   **Quick Switcher:** Press `Super+P` (or your configured shortcut) to open a search dialog. Type the name of a Scene and press `Enter` to instantly launch or switch to it.

### Detailed Guide: Configuring Scenes

Clicking "New Scene" or "Edit Scene" opens the configuration window. Here you can define every aspect of your Scene across several tabs:

*   **General:** Set the name and a custom icon.
*   **Applications:** Add or remove applications from the Scene and toggle whether they should launch automatically.
*   **Environment:** Define custom environment variables.
*   **Workspace:** Pin the Scene to a specific workspace and/or monitor.
*   **Advanced:** Configure advanced Distrobox settings like volumes and init hooks.

### Command-Line (CLI) Reference

Podium includes a powerful CLI for scripting and advanced management.

```bash
# List all scenes
podium scene list

# Start a scene
podium scene start "My First Scene"

# Stop a scene
podium scene stop "My First Scene"

# Add an application to a scene
podium scene add-app "My First Scene" --name neofetch
```

For more commands, run `podium --help`.

## For Developers

### Development Setup & Building from Source

This project is written in Python using GTK 4 and Libadwaita. The companion extension is written in GJS.

1.  **Clone the repository:**
    ```bash
    git clone https://github.com/your-repo/podium.git
    cd podium
    ```
2.  **Install development dependencies:**
    *(A list of required packages, like `meson`, `python3-gobject`, etc., will be provided here.)*
3.  **Build and run the application:**
    ```bash
    meson setup build
    meson compile -C build
    ./build/src/podium
    ```

### Configuration File Locations

Podium stores its configuration in your user directory:
*   **Scene Definitions:** `~/.config/podium/scenes/*.ini`
*   **Podium Metadata:** `~/.config/podium/metadata/*.json`
*   **Play Definitions:** `~/.config/podium/plays/*.json`

### D-Bus API

The main application provides a D-Bus service for communication with the GNOME extension. This API is used for querying project status and triggering actions. A detailed specification is available in `spec/03-dbus-api-responsibilities.md`.

### Security Model

Podium runs commands to manage containers via the user's Podman REST API service, which runs with user-level privileges. The Flatpak package will require specific permissions to access this service and to create `.desktop` files in `~/.local/share/applications`. These permissions are defined in the Flatpak manifest and are necessary for the application to function.

## Troubleshooting & FAQ

*(This section will be populated with common questions and solutions.)*

*   **Q: The top bar indicator shows "Disconnected." What do I do?**
    *   A: This means the companion GNOME extension cannot communicate with the main Podium application. Make sure the main application is running. If it is, try restarting the GNOME Shell (`Alt+F2`, type `r`, press `Enter` on X11) or logging out and back in.
*   **Q: A Scene failed to create. Where can I find the logs?**
    *   A: Detailed logs are stored in `~/.cache/podium/podium.log`. You can also view the error directly in the error dialog that appears.

## Project Status

Podium is a new project — the core library, dashboard, CLI, and GNOME extension are all implemented, but it hasn't seen much real-world usage yet. If you try it out, feedback is very welcome! Feel free to open an issue for:

- General impressions or suggestions
- Bug reports
- Feature ideas
- Questions about the architecture or how things work

This is a solo project and development happens in bursts, so responses may not be instant, but all feedback is appreciated and read.