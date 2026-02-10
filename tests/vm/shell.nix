{ pkgs ? import <nixpkgs> {} }:

pkgs.mkShell {
  buildInputs = with pkgs; [
    # VM (QEMU with KVM)
    qemu

    # Cloud-init ISO creation
    cdrtools      # provides mkisofs
    cloud-utils   # provides cloud-localds

    # SSH + file transfer
    openssh
    rsync
  ];

  shellHook = ''
    echo "Podium VM test environment"
    echo "  - qemu:           $(qemu-system-x86_64 --version 2>/dev/null | head -1)"
    echo "  - mkisofs:        $(which mkisofs 2>/dev/null || echo 'not found')"
    echo "  - cloud-localds:  $(which cloud-localds 2>/dev/null || echo 'not found')"
    echo ""
    echo "Run: ./run_vm_tests.sh"
  '';
}
