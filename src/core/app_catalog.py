"""Built-in application catalog for the App Store picker."""

from dataclasses import dataclass, field

from core.models import AppSource


@dataclass
class CatalogEntry:
    """A single application available for installation."""

    id: str
    name: str
    description: str
    icon: str = "application-x-executable"
    source: AppSource = AppSource.APT
    flatpak_id: str = ""
    categories: list[str] = field(default_factory=list)


# Built-in catalog of popular desktop applications
CATALOG: list[CatalogEntry] = [
    # --- Browsers ---
    CatalogEntry(
        id="firefox",
        name="Firefox",
        description="Open-source web browser",
        icon="firefox",
        categories=["browser", "internet"],
    ),
    CatalogEntry(
        id="chromium-browser",
        name="Chromium",
        description="Open-source web browser by Google",
        icon="chromium-browser",
        categories=["browser", "internet"],
    ),
    CatalogEntry(
        id="epiphany-browser",
        name="GNOME Web",
        description="Simple and clean web browser for GNOME",
        icon="org.gnome.Epiphany",
        categories=["browser", "internet"],
    ),
    # --- Editors ---
    CatalogEntry(
        id="com.visualstudio.code",
        name="Visual Studio Code",
        description="Lightweight code editor by Microsoft",
        icon="com.visualstudio.code",
        source=AppSource.FLATPAK,
        flatpak_id="com.visualstudio.code",
        categories=["editor", "development"],
    ),
    CatalogEntry(
        id="neovim",
        name="Neovim",
        description="Hyperextensible Vim-based text editor",
        icon="nvim",
        categories=["editor", "development"],
    ),
    CatalogEntry(
        id="gnome-text-editor",
        name="GNOME Text Editor",
        description="Simple text editor for GNOME",
        icon="org.gnome.TextEditor",
        categories=["editor"],
    ),
    CatalogEntry(
        id="emacs",
        name="Emacs",
        description="Extensible, customizable text editor",
        icon="emacs",
        categories=["editor", "development"],
    ),
    # --- Dev Tools ---
    CatalogEntry(
        id="git",
        name="Git",
        description="Distributed version control system",
        icon="git",
        categories=["development"],
    ),
    CatalogEntry(
        id="nodejs",
        name="Node.js",
        description="JavaScript runtime built on V8",
        icon="nodejs",
        categories=["development"],
    ),
    CatalogEntry(
        id="python3",
        name="Python 3",
        description="High-level programming language",
        icon="python3",
        categories=["development"],
    ),
    CatalogEntry(
        id="rustc",
        name="Rust",
        description="Systems programming language",
        icon="rust",
        categories=["development"],
    ),
    CatalogEntry(
        id="build-essential",
        name="Build Essential",
        description="C/C++ compiler and development tools",
        icon="utilities-terminal",
        categories=["development"],
    ),
    # --- Graphics ---
    CatalogEntry(
        id="gimp",
        name="GIMP",
        description="GNU Image Manipulation Program",
        icon="gimp",
        categories=["graphics", "media"],
    ),
    CatalogEntry(
        id="inkscape",
        name="Inkscape",
        description="Professional vector graphics editor",
        icon="inkscape",
        categories=["graphics", "media"],
    ),
    CatalogEntry(
        id="org.blender.Blender",
        name="Blender",
        description="3D creation suite",
        icon="blender",
        source=AppSource.FLATPAK,
        flatpak_id="org.blender.Blender",
        categories=["graphics", "media"],
    ),
    # --- Media ---
    CatalogEntry(
        id="vlc",
        name="VLC",
        description="Multimedia player and framework",
        icon="vlc",
        categories=["media"],
    ),
    CatalogEntry(
        id="audacity",
        name="Audacity",
        description="Audio editor and recorder",
        icon="audacity",
        categories=["media"],
    ),
    CatalogEntry(
        id="com.obsproject.Studio",
        name="OBS Studio",
        description="Video recording and live streaming",
        icon="com.obsproject.Studio",
        source=AppSource.FLATPAK,
        flatpak_id="com.obsproject.Studio",
        categories=["media"],
    ),
    # --- Office ---
    CatalogEntry(
        id="libreoffice",
        name="LibreOffice",
        description="Full-featured office productivity suite",
        icon="libreoffice-main",
        categories=["office"],
    ),
    CatalogEntry(
        id="thunderbird",
        name="Thunderbird",
        description="Email, calendar, and chat client",
        icon="thunderbird",
        categories=["office", "internet"],
    ),
    CatalogEntry(
        id="gnome-calendar",
        name="GNOME Calendar",
        description="Simple calendar application for GNOME",
        icon="org.gnome.Calendar",
        categories=["office"],
    ),
    # --- Utilities ---
    CatalogEntry(
        id="htop",
        name="htop",
        description="Interactive process viewer",
        icon="utilities-system-monitor",
        categories=["utility"],
    ),
    CatalogEntry(
        id="tmux",
        name="tmux",
        description="Terminal multiplexer",
        icon="utilities-terminal",
        categories=["utility"],
    ),
    CatalogEntry(
        id="curl",
        name="curl",
        description="Command-line HTTP client",
        icon="utilities-terminal",
        categories=["utility", "development"],
    ),
    CatalogEntry(
        id="jq",
        name="jq",
        description="Command-line JSON processor",
        icon="utilities-terminal",
        categories=["utility", "development"],
    ),
    # --- Communication ---
    CatalogEntry(
        id="org.signal.Signal",
        name="Signal",
        description="Private messenger",
        icon="signal-desktop",
        source=AppSource.FLATPAK,
        flatpak_id="org.signal.Signal",
        categories=["internet"],
    ),
    CatalogEntry(
        id="org.telegram.desktop",
        name="Telegram",
        description="Cloud-based messaging app",
        icon="telegram",
        source=AppSource.FLATPAK,
        flatpak_id="org.telegram.desktop",
        categories=["internet"],
    ),
]


def search_catalog(
    query: str = "",
    source_filter: AppSource | None = None,
    category_filter: str | None = None,
) -> list[CatalogEntry]:
    """Search the catalog by name/description, optionally filtered by source or category."""
    results = CATALOG

    if source_filter is not None:
        results = [e for e in results if e.source == source_filter]

    if category_filter:
        cat_lower = category_filter.lower()
        results = [e for e in results if cat_lower in e.categories]

    if query:
        q = query.lower()
        results = [
            e
            for e in results
            if q in e.name.lower() or q in e.description.lower() or q in e.id.lower()
        ]

    return results


def get_catalog_entry(app_id: str) -> CatalogEntry | None:
    """Look up a catalog entry by its ID."""
    for entry in CATALOG:
        if entry.id == app_id:
            return entry
    return None


def list_categories() -> list[str]:
    """Return a sorted, deduplicated list of all categories in the catalog."""
    cats: set[str] = set()
    for entry in CATALOG:
        cats.update(entry.categories)
    return sorted(cats)
