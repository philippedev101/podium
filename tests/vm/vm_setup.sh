#!/bin/bash
# Provision the Fedora VM with GNOME desktop, Podman, Distrobox, and Podium.
set -euo pipefail

echo "=== Installing GNOME desktop and dependencies ==="
dnf install -y --setopt=install_weak_deps=False \
    gnome-shell gnome-session gdm \
    podman distrobox \
    xdotool scrot xdg-utils dbus-tools \
    python3 python3-pip python3-gobject gtk4 libadwaita \
    glib2-devel  # for glib-compile-resources

echo "=== Setting graphical target ==="
systemctl set-default graphical.target

echo "=== Enabling GDM auto-login for vagrant user ==="
mkdir -p /etc/gdm
cat > /etc/gdm/custom.conf <<'GDMCONF'
[daemon]
AutomaticLoginEnable=True
AutomaticLogin=vagrant
GDMCONF

echo "=== Enabling user Podman socket ==="
# This runs on first login via systemd user session
loginctl enable-linger vagrant

echo "=== Installing uv and project dependencies ==="
sudo -u vagrant bash -c '
    curl -LsSf https://astral.sh/uv/install.sh | sh
    export PATH="$HOME/.local/bin:$PATH"
    cd /home/vagrant/podium
    uv sync
'

echo "=== Compiling GResources ==="
cd /home/vagrant/podium/src
glib-compile-resources --sourcedir=. dashboard/podium.gresource.xml

echo "=== Building GNOME Shell extension ==="
if command -v bun &>/dev/null; then
    BUN=bun
else
    # Install bun if not present
    sudo -u vagrant bash -c 'curl -fsSL https://bun.sh/install | bash'
    BUN="/home/vagrant/.bun/bin/bun"
fi
cd /home/vagrant/podium/extension
sudo -u vagrant $BUN install
sudo -u vagrant $BUN run build

echo "=== Installing GNOME Shell extension ==="
EXT_DIR="/home/vagrant/.local/share/gnome-shell/extensions/podium@philippedev101"
sudo -u vagrant mkdir -p "$EXT_DIR"
sudo -u vagrant cp -r dist/* "$EXT_DIR/"

echo "=== Provisioning complete. Reboot to start GNOME. ==="
