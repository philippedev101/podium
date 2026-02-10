#!/bin/bash
# Top-level entry point for VM integration tests.
# Usage: ./run_vm_tests.sh
#
# Prerequisites:
#   - vagrant (with vagrant-libvirt plugin)
#   - libvirt/qemu
#   - ~10 minutes for first run (VM provisioning)
set -euo pipefail

cd "$(dirname "$0")"

echo "=== Creating/starting VM ==="
vagrant up

echo "=== Rebooting VM to start GNOME session ==="
vagrant reload
sleep 30  # Wait for GNOME session to fully start

echo "=== Enabling GNOME Shell extension ==="
vagrant ssh -c "gnome-extensions enable podium@philippedev101 2>/dev/null || true"
sleep 5

echo "=== Running test scenarios ==="
vagrant ssh -c "cd /home/vagrant/podium && .venv/bin/python tests/vm/test_runner.py"
RESULT=$?

echo "=== Collecting results ==="
mkdir -p screenshots
vagrant ssh -c "cat /tmp/podium-test-report.json" > test-report.json 2>/dev/null || true
vagrant scp :~/podium/tests/vm/screenshots/* screenshots/ 2>/dev/null || true

echo ""
if [ -f test-report.json ]; then
    echo "Report saved to: tests/vm/test-report.json"
    cat test-report.json
fi

echo ""
echo "Screenshots saved to: tests/vm/screenshots/"

echo ""
read -p "Destroy VM? [y/N] " -n 1 -r
echo
if [[ $REPLY =~ ^[Yy]$ ]]; then
    vagrant destroy -f
    echo "VM destroyed."
else
    echo "VM kept running. Destroy later with: cd tests/vm && vagrant destroy -f"
fi

exit $RESULT
