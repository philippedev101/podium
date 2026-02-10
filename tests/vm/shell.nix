{ pkgs ? import <nixpkgs> {} }:

pkgs.mkShell {
  buildInputs = with pkgs; [
    # VM management
    libvirt
    virt-manager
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
    echo "  - mkisofs:       $(which mkisofs 2>/dev/null || echo 'not found')"
    echo "  - cloud-localds: $(which cloud-localds 2>/dev/null || echo 'not found')"
    echo "  - virt-install:  $(which virt-install 2>/dev/null || echo 'not found')"
    echo ""
    echo "Make sure libvirtd is running: sudo systemctl start libvirtd"
    echo "Then run: ./run_vm_tests.sh"
  '';
}
