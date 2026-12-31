# LanDisk

A portable x86-64 LAN-only network block-device appliance. Boot a separate PC from a USB live ISO, obtain an address from the existing router using DHCP, advertise a friendly hostname and DNS-SD service on the local network, and export selected physical drives over Linux NBD.

A Rust client on the laptop discovers the appliance and attaches an export as a normal Linux block device such as /dev/nbd0. It appears in lsblk and can be partitioned, formatted, imaged, or flashed with standard Linux tools. This is raw block access, not a network file share.

Boundaries: LAN-only; DHCP client only; mDNS/DNS-SD local discovery; paired-client authentication with mandatory TLS; read-only by default; explicit writable unlock and one-writer lease; never export the boot medium or running-system disks; no automatic export or mount.

Status: bootstrap only. No usable ISO or verified block-I/O path exists yet. Do not use with valuable disks before end-to-end verification.
