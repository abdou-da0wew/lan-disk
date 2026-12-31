# LanDisk TODO

## First release
- [ ] Build dual BIOS/UEFI x86-64 live ISO from pinned Buildroot.
- [ ] Run RAM-root live system and positively identify/exclude boot medium.
- [ ] Obtain/renew DHCPv4; validate DHCPv6/IPv6 where enabled.
- [ ] Advertise unique hostname and _landisk._tcp.local.
- [ ] Bind services to LAN addresses only; nftables default deny.
- [ ] Implement Rust manager for inventory, policy, pairing, export lifecycle and status.
- [ ] Integrate NBD server with proven mandatory mutual TLS.
- [ ] Implement Rust Linux client for discovery, pairing, attach and detach.
- [ ] Show remote block device in lsblk.
- [ ] Support read-only default and explicit exclusive writable lease.
- [ ] Verify flashing a test image to a sacrificial USB drive attached to appliance.
- [ ] Complete QEMU and physical-hardware verification with checksums.

## Risks to close early
- Verify Buildroot NBD TLS/GnuTLS integration and run negative/positive client-certificate handshake tests.
- Prove BIOS/UEFI hybrid ISO construction.
- Fail closed when boot USB identity is unknown.
- Test actual storage/Ethernet driver coverage.
- Make Colab builds restartable and export artifacts outside the VM.
