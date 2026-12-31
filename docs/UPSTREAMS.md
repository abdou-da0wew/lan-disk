# Upstream components and version policy

| Component | Initial pin | Reason / verification |
|---|---|---|
| Buildroot | 2026.11, commit fdd5941e9753447802dc5fdcd67da3fc31f86659 | Stable release; exact Git commit checked by the build |
| Linux kernel | 6.18.71 | Current 6.18 long-term patch release; archive SHA-256 checked before Buildroot uses it |
| NBD | 3.26.1 | Buildroot 2026.11 package version; TLS is forced through GnuTLS |
| dhcpcd | 10.5.2 | Buildroot 2026.11 package version; appliance is a DHCP client |
| mDNS | mdns-sd 0.23.1 | IPv4/IPv6 DNS-SD advertise and browse; lock in Cargo.lock when daemon workspace is added |
| Rust | Stable toolchain | Exact version will be locked with the daemon/client and Buildroot target support |

## Integrity rules

- Never build from Buildroot master or an unpinned Linux archive.
- The Colab builder verifies the Buildroot commit and Linux kernel SHA-256 before compilation.
- Buildroot extra hashes are stored in buildroot-external/patches/linux/6.18.71/linux.hash and buildroot-external/patches/linux-headers/6.18.71/linux-headers.hash, enabled through BR2_GLOBAL_PATCH_DIR. Both files are required: `linux` and `linux-headers` are separate Buildroot packages sharing one tarball, and hash lookup is per package name (`patches/<pkg>/<version>/<pkg>.hash`).
- Commit Cargo.lock and the Rust toolchain file when Rust crates are added.
- Record compiler versions and the project Git commit in every release manifest.

## NBD TLS integration

NBD 3.26.1 detects GnuTLS optionally by default. The Buildroot external.mk appends --with-gnutls and adds gnutls to NBD_DEPENDENCIES. Upstream configure treats an explicitly requested but missing GnuTLS installation as a fatal configuration error, so the package cannot silently fall back to a plaintext-only build.

The appliance must not start an NBD listener until the generated nbd-server has been verified to expose its TLS options and a real client/server mutual-TLS test has passed.


## NBD client certificate enforcement

The NBD protocol leaves client certificate requirements to each server implementation. NBD 3.26.1's server configures a trust store and verifies peer certificates, but its default GnuTLS request mode is GNUTLS_CERT_REQUEST. That does not require every peer to present a certificate.

LanDisk patches nbd-server.c under buildroot-external/patches/nbd/3.26.1/ to use GNUTLS_CERT_REQUIRE. The patch was dry-run applied against the exact upstream 3.26.1 release tarball. The Buildroot build must prove the patched source and HAVE_GNUTLS=1, followed by a negative test without a client certificate and a positive test using a certificate signed by the appliance CA.


## Physical block-device exports

The NBD 3.26.1 server opens the configured export path and uses BLKGETSIZE64 to discover a Linux block device's capacity when the kernel exposes that ioctl. It falls back to fstat and lseek size detection. This supports exporting an actual block-device node, rather than requiring an image file. The source was checked in the exact 3.26.1 release archive.
