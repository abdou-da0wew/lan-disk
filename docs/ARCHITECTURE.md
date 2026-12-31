# Architecture

## Runtime topology
LanDisk runs on the PC that physically owns the disks. Colab is only a build runner. The laptop is a separate Linux client.

LAN router (DHCP server):
- DHCP lease to LanDisk PC booted from the live USB, with attached SATA/NVMe/USB drives, Rust manager, userspace nbd-server, and mDNS/DNS-SD advertiser.
- DHCP lease to Linux laptop, with Rust client, mDNS browser, nbd-client and the kernel NBD module. The remote drive appears as /dev/nbdN in lsblk.

No router, NAT, bridge, access point, DHCP server, tunnel, public endpoint, or internet-facing service belongs in the appliance.

## Technology baseline

| Area | Selection | Constraint |
|---|---|---|
| Architecture | x86-64 | Generic PC target, hardware coverage must be tested |
| Build system | Buildroot 2026.11 | Pinned release, BR2_EXTERNAL |
| Kernel | Linux 6.18.71 LTS | Pin exact patch and verify signature |
| Runtime root | Initramfs | Root lives in RAM |
| Boot | GRUB2 + xorriso hybrid ISO | Test BIOS and UEFI independently |
| Owned userspace | Rust | Daemon, client, discovery, inventory, policy |
| Block transport | Linux NBD + upstream nbd-server/nbd-client | No custom protocol or driver |
| Discovery | mdns-sd Rust crate | _landisk._tcp.local. |
| Addressing | DHCP client | Router owns DHCP |
| Firewall | nftables | Default deny |
| Security | Local pairing CA + mutual TLS | Required for control and NBD |

Buildroot and kernel versions are pinned independently. Updating either is a deliberate maintenance change.

## NBD data path
The Linux NBD kernel client maps a remote export to a local block device. The client loads the NBD module; the NBD server is userspace on the appliance. This provides a normal /dev/nbdN device usable with lsblk, fdisk, parted, dd and other block tools. NBD 3.26.1 opens the configured export path and detects block-device size using BLKGETSIZE64 when available, with fstat/lseek fallbacks; a physical /dev node can be exported directly.

Use upstream NBD. The project owns inventory, policy, pairing, authorization and process lifecycle, not a new block protocol. NBD supports TLS negotiation, but Buildroot's nbd package does not currently declare GnuTLS as a dependency. The package integration must be extended and the resulting build must prove TLS is actually enabled. This is an early build gate.

## Rust boundary
Rust is primary for the appliance daemon and state machine, sysfs/udev inventory, network and hotplug monitoring, mDNS/DNS-SD, pairing, credentials, control protocol, export policy, NBD process lifecycle, laptop CLI, attach/detach and tests.

The upstream Linux kernel and existing NBD tools provide kernel and transport functions. No custom kernel driver is planned. C remains in the upstream kernel and dependencies; add a C shim only if a real ABI requires it. Buildroot provides Cargo package infrastructure for target Rust binaries.

## DHCP, hostname and advertising
The appliance is a DHCP client, not a DHCP server. DHCP supplies address, subnet, router, DNS options, lease duration, renewals and recovery after link changes. V1 targets DHCPv4 and DHCPv6 IA_NA address assignment, with IPv6 router advertisements/SLAAC enabled as well. The client must handle lease renew/rebind, address changes and link recovery. If the router only offers DHCPv4, the appliance remains fully usable over IPv4.

The appliance advertises a unique hostname such as landisk-a1b2c3.local and DNS-SD service _landisk._tcp.local. TXT metadata is limited to protocol version, port, TLS-required status and capabilities. The laptop browses DNS-SD rather than scanning arbitrary ports.

DHCP is address assignment; mDNS is local discovery. mDNS advertisements are untrusted and do not authorize access. Automatic discovery expects both devices on the same LAN link.

## Live boot and boot-media exclusion
The target boots from a hybrid ISO written to USB and loads its runtime root into RAM. V1 has no installer. The USB remains attached but must never be exported.

Boot-device identification is a high-risk proof point: after switching to an initramfs root, the root filesystem no longer identifies the physical USB by ordinary mount ancestry. The bootloader/initramfs must pass and verify a stable boot-device identifier. If the manager cannot identify it, exports must fail closed rather than guessing.

The base system should be immutable. Logs and mutable state live in RAM/volatile storage. No exported disk is used for the root filesystem, swap or persistent appliance state.

## Export lifecycle
1. Enumerate block devices, partitions, mounts, holders and active swap.
2. Exclude boot/system media and every busy/in-use device.
3. Display candidates; never auto-export.
4. Export read-only by default.
5. Require explicit unlock and an exclusive lease for writes.
6. Start nbd-server bound to the DHCP-assigned LAN address, with per-export client allowlist and mandatory TLS.
7. Attach from the paired laptop with nbd-client and its certificate.
8. On detach, stop new requests, flush writes, disconnect, release lease and remove export.
9. On link loss/removal, mark state uncertain and require recovery checks before writes resume.

## Build/release pipeline
Git is the source of truth. The repository contains the Buildroot external tree, board config, patches, Rust workspace, tests, scripts and Colab notebook. Buildroot itself is fetched at its pinned release.

Colab checks out an explicit project Git ref, fetches pinned upstream versions, validates pins, compiles with bounded parallelism, runs static/QEMU checks, generates ISO + SHA-256 + build manifest + logs, then exports artifacts to Drive or download. Colab is not a runtime host, relay, proxy or web server. Builds must be restartable because the VM is temporary.

The ISO must boot in both legacy BIOS and UEFI. Buildroot's simplest hybrid option is bootloader-specific, so the GRUB2/xorriso layout must be prototyped and checked using SeaBIOS and OVMF. An .iso extension alone does not prove hybrid USB bootability.


## Firmware security

The first release supports legacy BIOS and UEFI boot through GRUB2, but does not ship a signed Secure Boot chain. Disable Secure Boot for v1. Secure Boot signing and key enrollment are a separate release milestone.
