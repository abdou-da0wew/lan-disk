# Roadmap

Every milestone requires evidence. Files existing is not proof of behavior.

## M0 - Architecture and dependency lock
- [x] Confirm LAN-only scope and DHCP-client role.
- [x] Select NBD rather than a custom block protocol.
- [x] Select Buildroot external tree and Rust userspace architecture.
- [x] Define discovery and security boundary.
- [x] Force NBD 3.26.1 GnuTLS support and patch the server to require client certificates; dry-run applied against the exact release tarball.
- [x] Build NBD and prove HAVE_GNUTLS=1 (build gate in colab/build.py).
- [ ] Pass negative/positive mutual-TLS handshake tests.
- [x] Prove the hybrid ISO boots under BIOS and UEFI (QEMU SeaBIOS and OVMF reached the login prompt).

## M1 - Git and build skeleton
- [x] Add Buildroot external-tree metadata and x86-64 defconfig.
- [x] Add reproducible source pins/checksums.
- [x] Add Colab notebook and build entry point.
- [x] Produce a diagnostic first-boot ISO with console logs.
- [x] Commit baseline and record build environment.

## M2 - Bootable live OS
- [x] Boot in QEMU under SeaBIOS and OVMF.
- [ ] Boot on target PC from flashed USB.
- [ ] Verify initramfs root, RAM use and boot-medium exclusion.
- [ ] Verify Ethernet driver/link, DHCPv4 lease and renewal.
- [ ] Verify DHCPv6/IPv6 behavior where enabled.

## M3 - LAN discovery
- [ ] Publish unique hostname and DNS-SD service.
- [ ] Resolve appliance from laptop without knowing its IP.
- [ ] Test DHCP renewal, link loss/recovery, name conflict and multiple NICs.
- [ ] Verify same-link discovery and absence of WAN listeners.

## M4 - Block export service
- [ ] Enumerate SATA/NVMe/USB through sysfs/udev.
- [ ] Identify and exclude boot/system media.
- [ ] Implement export state machine.
- [ ] Integrate nbd-server and prove mandatory TLS.
- [ ] Enforce read-only default and exclusive writer lease.
- [ ] Implement clean flush/disconnect.

## M5 - Rust laptop client
- [ ] Browse LanDisk DNS-SD service.
- [ ] Pair and validate appliance identity.
- [ ] Show disks and stable identities.
- [ ] Attach read-only exports.
- [ ] Verify lsblk shows remote device.
- [ ] Add writable attach and safe detach.

## M6 - End-to-end verification/release
- [ ] Test two physical PCs on one LAN.
- [ ] Flash a test image to a sacrificial USB on the appliance.
- [ ] Verify image hash and target media contents.
- [ ] Test disconnects, DHCP renewal, stale services, unauthorized clients and writer contention.
- [ ] Publish ISO, SHA-256, build manifest and recovery instructions.

V1 is not usable until M2-M6 pass. Do not use valuable disks before the end-to-end checks.
