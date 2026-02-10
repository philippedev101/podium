#!/bin/bash
# Top-level entry point for VM integration tests.
#
# Usage:
#   ./run_vm_tests.sh              # Full run (create VM, run all tiers, collect results)
#   ./run_vm_tests.sh --tier 1     # Only headless tests
#   ./run_vm_tests.sh --provision  # Re-provision existing VM
#   ./run_vm_tests.sh --destroy    # Destroy the VM
#
# Prerequisites:
#   - libvirt + QEMU (virsh, virt-install, qemu-img on PATH)
#   - cloud-localds or genisoimage (for cloud-init ISO)
#   - ~10 minutes for first run (cloud image download + provisioning)
set -euo pipefail

cd "$(dirname "$0")"
PROJECT_ROOT="$(cd ../.. && pwd)"

TIER_ARG=""
PROVISION_ONLY=false
DESTROY_ONLY=false

while [[ $# -gt 0 ]]; do
    case $1 in
        --tier) TIER_ARG="--tier $2"; shift 2;;
        --provision) PROVISION_ONLY=true; shift;;
        --destroy) DESTROY_ONLY=true; shift;;
        --skip-containers) TIER_ARG="$TIER_ARG --skip-containers"; shift;;
        *) echo "Unknown option: $1"; exit 1;;
    esac
done

if $DESTROY_ONLY; then
    echo "=== Destroying VM ==="
    python3 -c "
import sys; sys.path.insert(0, '.')
from helpers.vm import destroy_vm
destroy_vm()
print('VM destroyed.')
"
    exit 0
fi

# Check prerequisites
for cmd in qemu-system-x86_64 qemu-img curl rsync ssh; do
    if ! command -v "$cmd" &>/dev/null; then
        echo "ERROR: '$cmd' not found. Run: nix-shell shell.nix"
        exit 1
    fi
done

# Need at least one ISO creation tool
if ! command -v cloud-localds &>/dev/null && \
   ! command -v genisoimage &>/dev/null && \
   ! command -v mkisofs &>/dev/null; then
    echo "ERROR: No ISO creation tool found. Run: nix-shell shell.nix"
    exit 1
fi

echo "=== Creating/starting VM ==="
python3 -c "
import sys; sys.path.insert(0, '.')
from helpers.vm import create_vm, is_vm_running, wait_for_ssh
if is_vm_running():
    print('VM already running')
else:
    create_vm()
print('Waiting for SSH...')
if wait_for_ssh(timeout=300):
    print('SSH ready!')
else:
    print('ERROR: SSH timeout'); sys.exit(1)
"

echo "=== Syncing project to VM ==="
python3 -c "
import sys; sys.path.insert(0, '.')
from helpers.vm import copy_to_vm
copy_to_vm('$PROJECT_ROOT', '/home/podium/podium')
"

echo "=== Setting up Podium in VM ==="
python3 -c "
import sys; sys.path.insert(0, '.')
from helpers.vm import run_in_vm
# Install uv and sync deps
r = run_in_vm('curl -LsSf https://astral.sh/uv/install.sh | sh', timeout=120)
print(r.stdout[-200:] if r.stdout else '')
r = run_in_vm('cd ~/podium && ~/.local/bin/uv sync', timeout=300)
print(r.stdout[-200:] if r.stdout else '')
if r.returncode != 0:
    print('STDERR:', r.stderr[-500:]); sys.exit(1)
# Compile GResources
r = run_in_vm('cd ~/podium/src && glib-compile-resources --sourcedir=. dashboard/podium.gresource.xml')
print('GResources:', 'OK' if r.returncode == 0 else r.stderr[:200])
"

if $PROVISION_ONLY; then
    echo "=== Provisioning complete ==="
    exit 0
fi

echo "=== Running test scenarios ==="
python3 -c "
import sys; sys.path.insert(0, '.')
from helpers.vm import run_in_vm
r = run_in_vm(
    'cd ~/podium && .venv/bin/python tests/vm/test_runner.py $TIER_ARG',
    timeout=600,
)
print(r.stdout)
if r.stderr:
    print('STDERR:', r.stderr[-500:])
sys.exit(r.returncode)
"
RESULT=$?

echo "=== Collecting results ==="
mkdir -p screenshots
python3 -c "
import sys; sys.path.insert(0, '.')
from helpers.vm import copy_from_vm
from pathlib import Path
copy_from_vm('/tmp/podium-test-report.json', Path('test-report.json'))
" 2>/dev/null || true

if [ -f test-report.json ]; then
    echo ""
    echo "Report:"
    python3 -m json.tool test-report.json 2>/dev/null || cat test-report.json
fi

echo ""
echo "Screenshots saved to: tests/vm/screenshots/"

echo ""
echo "VM is still running. To destroy: ./run_vm_tests.sh --destroy"

exit $RESULT
