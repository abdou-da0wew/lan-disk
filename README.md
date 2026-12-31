# LanDisk

A portable x86-64 LAN-only network block-device appliance. Boot a separate PC from a USB live ISO, obtain an address from the existing router using DHCP, advertise a friendly hostname and DNS-SD service on the local network, and export selected physical drives over Linux NBD.

A Rust client on the laptop discovers the appliance and attaches an export as a normal Linux block device such as /dev/nbd0. It appears in lsblk and can be partitioned, formatted, imaged, or flashed with standard Linux tools. This is raw block access, not a network file share.

Boundaries: LAN-only; DHCP client only; mDNS/DNS-SD local discovery; paired-client authentication with mandatory TLS; read-only by default; explicit writable unlock and one-writer lease; never export the boot medium or running-system disks; no automatic export or mount.

Status: bootstrap only. No usable ISO or verified block-I/O path exists yet. Do not use with valuable disks before end-to-end verification.

## Build

Builds run on a disposable Google Colab VM through the official Colab CLI. See colab/README.md for the full flow:

    make colab-build   # provision VM, install pinned deps, clone pushed ref, build ISO
    make colab-fetch   # download ISO, SHA-256, manifest and build log into releases/
    make colab-stop    # release the VM
