{ pkgs ? import <nixpkgs> {} }:
pkgs.mkShell {
  buildInputs = with pkgs; [
    # Build system
    meson
    ninja
    pkg-config

    # Python
    python3
    uv

    # i18n
    gettext

    # GTK4
    gtk4
    gobject-introspection
    python3Packages.pygobject3

    # Extension
    nodejs

    # Desktop file validation
    desktop-file-utils
    appstream
    glib
  ];
}
