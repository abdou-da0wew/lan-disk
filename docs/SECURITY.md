# Security and disk safety

Raw block-device access can overwrite partition tables, bootloaders, filesystems and operating systems. These are implementation requirements.

## Network boundary
- DHCP client only; never run a DHCP server.
- No routing, forwarding, NAT, bridge, Wi-Fi AP, tunnel, relay, public endpoint or router port-forward.
- Bind listeners only to the active LAN address/interface. Never bind wildcard addresses.
- nftables input, output and forward policies are default deny. The appliance must not forward packets or initiate arbitrary outbound connections.
- Allow established traffic, DHCP client traffic/replies, IPv6 neighbor discovery/router advertisements, mDNS UDP/5353 on the local link, and NBD/control ports only from the directly connected subnet and selected LAN interface.
- Outbound traffic is limited to DHCP client packets, mDNS multicast and required IPv6 neighbor/router-discovery packets. Do not permit general DNS/HTTP/HTTPS egress or forwarding.
- Update listeners and firewall rules after DHCP renew, address change, link loss or interface replacement.
- mDNS records are untrusted hints, never authorization.
- No web admin dashboard in v1.

## Identity and authentication
- Pairing is explicit and locally approved.
- Each paired client receives a unique certificate; the private key stays on that client.
- Control and NBD transport require mutual TLS.
- NBD TLS is mandatory; no plaintext fallback or downgrade.
- The NBD server patch changes its GnuTLS client-certificate request from optional to required. A client without a certificate must fail the TLS handshake.
- Verify appliance identity and client certificate authorization against a dedicated local CA.
- Support credential revocation. A future revocation list must be applied before the first export becomes writable.
- Per-export IP/CIDR allowlists are defense in depth, not authentication.

Buildroot's NBD package must be built with --with-gnutls. The LanDisk version-specific patch must be present, and tests must prove both that an uncredentialed client is rejected and a valid paired client is accepted. A successful TLS-only build is not sufficient evidence.

## Disk safeguards
- Never automatically export or mount drives.
- Exclude boot USB and devices backing the running system.
- Exclude mounted partitions, active swap, holders and already-leased devices.
- If boot-medium identity is uncertain, fail closed and disable exports.
- Start all exports read-only.
- Writable export requires explicit confirmation and an exclusive single-writer lease.
- Never permit local host mounts/writes while a remote writer lease is active.
- Identify disks by stable attributes (WWN, serial, model, sysfs topology), not only /dev/sdX.
- Re-check identity immediately before export and write unlock.
- Honor flushes and close the export before releasing its lease.
- On device removal or link loss, stop new operations and mark state uncertain. Never auto-resume writes.

## Client safeguards
- Require explicit appliance and disk selection.
- Show model, serial/WWN, capacity, mode and stable identity before attach.
- Attach read-only by default.
- Writable mode requires a second confirmation naming the target disk.
- Never run dd, format, partition or mount commands automatically.
- Show the resulting /dev/nbdN device.
- Flush and disconnect before releasing the device.

## Threat model

Designed to block outsiders on other networks, unauthenticated local devices, accidental WAN binds, accidental boot/system disk export, concurrent writers and stale discovery/address state.

Not solved by LAN-only design: a compromised device already on the LAN, hostile router/AP or multicast reflection, physical access, compromised paired laptop or stolen client key. LAN-only narrows exposure; it does not replace authentication or physical security.
