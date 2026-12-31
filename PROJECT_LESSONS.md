# LanDisk project lessons

Non-obvious facts discovered while building the appliance. Append entries with a date and keep them short.

## 2026-12-31 - Colab CLI kernel stdout and build timeouts
- `colab run` executes the uploaded script inside the Colab kernel, and `--timeout` counts silence on kernel output messages, not wall time.
- File-descriptor output of child processes (apt-get, git, make) never reaches the kernel stdout: only in-kernel `print()` is visible to the supervisor. `colab/remote_build.py` therefore runs `colab/build.py` and the input checks in-process with `runpy` instead of spawning them, and converts `SystemExit` to `RuntimeError` because an escaping `SystemExit` in-kernel can terminate the runtime.
- `colab/build.py` streams a bounded echo of logged commands (Buildroot `>>>` package headers, error lines, or one line every 10 seconds) while the complete output still goes to `build.log`. Without it, a one-to-two-hour Buildroot build is completely silent and `--timeout` kills the session mid-build.
- A timed-out `colab run --keep` leaves the session IDLE: the kernel stops executing and in-flight compilation is lost. On the first build, a clean reproducible run beats resuming half-built state; Buildroot `O=` trees do support incremental resume later.
- `colab ssh` from the laptop fails when the local ssh agent refuses the default identity or offers too many keys; `colab download`/`colab upload` do not use ssh and are unaffected.

## 2026-12-31 - Full audit: modular drivers and branch-tip pinning
- Kernel fragment set every storage/Ethernet/USB/netfilter driver to `=m`. Upstream `x86_64_defconfig` builds most of them `=y`; NVMe, IGB, IXGBE, USB_UAS and nf_tables are not in the defconfig at all. Modular would likely work (kmod + eudev module loading are enabled), but a live appliance that cannot see disks or Ethernet fails silently. Correction: build all of them `=y` in the fragment. Detection: compare fragment `=m` lines against the pinned kernel's `x86_64_defconfig` before trusting the fragment.
- Cloning a release branch and demanding HEAD equals the pinned commit breaks as soon as the stable branch advances. Correction: fetch and check out the exact commit (`git fetch --depth 1 origin <commit>`, falling back to a full fetch), then verify HEAD.
- Verified live during the audit: Buildroot commit/tag, NBD 3.26.1 and dhcpcd 10.5.2 package versions, kernel SHA-256 against kernel.org's signed sums file, NBD TLS patch dry-run, `external.mk` include order (after package files), `BR2_DL_DIR` matching the builder's pre-download path, hash lookup through `BR2_GLOBAL_PATCH_DIR`, and a zero-warning defconfig resolution.

## 2026-12-31 - linux-headers needs its own hash file
- First full build failed at `linux-headers`: `ERROR: No hash found for linux-6.18.71.tar.xz`. The audit had verified the hash mechanism for the `linux` package (`patches/linux/6.18.71/linux.hash`), but `linux-headers` is a separate Buildroot package with its own RAWNAME, so lookup went to `patches/linux-headers/6.18.71/linux-headers.hash`, which did not exist. With `BR2_DOWNLOAD_FORCE_CHECK_HASHES=y` a missing hash is a hard error, not a warning.
- Correction: ship both hash files with identical content; the offline checks now assert they match. Verified with `make printvars VARS=LINUX_HEADERS_HASH_FILES` (resolves to the patch-dir file) and a local `make linux-headers` run.
- Detection: for any custom-version package that shares a tarball with another package (kernel + headers), enumerate every package that downloads it (`printvars` per package) instead of assuming one hash file covers all of them.

## 2026-12-31 - Transient tar extraction failure on the Colab overlayfs
- Resumed build failed extracting linux-headers: `tar: arch/powerpc/configs: Directory renamed before its status could be extracted`, even though the SHA-256 check passed and the same tarball extracted cleanly both locally and in a manual test on the same VM (same GNU tar 1.35, same overlay filesystem). Deleting the partial `build/linux-headers-6.18.71` directory and re-running `make linux-headers` succeeded immediately.
- Diagnosis before retry: manual extraction of the identical tarball into a fresh directory on the VM (control experiment), tar version and filesystem type, and inspection of the partial build dir. The failure is a transient parallel-extraction race on overlayfs, not archive corruption and not a config defect; no `TAR_OPTIONS=--no-delay-directory-restore` workaround was needed.
- Detection: a tar "Directory renamed" error with a passing hash check and a successful manual extraction is this race. Clean the package build dir and retry that package target before changing the pipeline.

## 2026-12-31 - First ISO boots in QEMU; dhcpcd ia_na needs an interface block
- The hybrid ISO booted under both SeaBIOS and OVMF to the `landisk login:` prompt on the serial console: GRUB marker search, kernel, initramfs, udevd, dhcpcd and getty all work. DHCPv4 leasing works against QEMU user-net (10.0.2.15 acquired and rebound successfully).
- Boot log defect: `IA with IAID must belong in an interface block` — dhcpcd 10.5.2 ignores a global `ia_na` and never requests the DHCPv6 IA_NA. Correction: put `ia_na 1` under `interface *` (fnmatch pattern; predictable names like enp0s3 make `eth*` wrong). The offline checks now assert this shape.
- Early-boot `no interfaces have a carrier` is a timing race, not a failure: dhcpcd starts about a second before the emulated NIC reports link, then logs `waiting for carrier` / `carrier acquired` and proceeds. Judge DHCP by the lease file and `ip addr` after a wait, not by the first seconds of log.
- QEMU user-net also answers router advertisements (fec0::/64 via fe80::2), so IPv6 RA/SLAAC paths got exercised incidentally. No DHCPv6 server exists in user-net, so IA_NA completion remains unproven until tested on a real LAN.

## 2026-12-31 - dhcpcd denyinterfaces must precede the interface block
- With `ia_na 1` under `interface *`, dhcpcd also applied IPv4 BPF probing to the kernel's sit0 tunnel device (recurring `bpf_open: Invalid argument` / `sit0: BPF BOOTP exited unexpectedly`) and IAID handling to lo.
- Appending `denyinterfaces sit0` after the interface block changed nothing (verified live in the guest): options after an `interface` line are scoped to that block, so the global deny was parsed as interface-local and ignored. Correction: `denyinterfaces lo sit0` in the global section, above `interface *`. Verified live: after restart, zero new BPF errors, no lo/sit0 management, enp0s3 lease and IA_NA solicitation unaffected.
- Detection: any global-only dhcpcd option (`denyinterfaces`, `allowinterfaces`) placed after the first `interface` block is a no-op. The offline checks assert ordering for both `ia_na` and `denyinterfaces`.
- Rebuilt ISO bc968f5 verified in QEMU: boots to the login prompt, IA_NA solicited (IA type 3), IPv4 10.0.2.15 leased with default route, and zero BPF/sit0 lines in the dhcpcd log.

## 2026-12-31 - QEMU passed, real Terascale 2 hardware goes black after GRUB
- Target PC (i7 Sandy Bridge, Radeon HD 5000/6000 Terascale 2, 512 MB): GRUB menu renders (UEFI entry), then black screen; menu-editing `nomodeset` froze at "Booting a command list...". QEMU (std VGA) never reproduced this — virtual hardware hid a real GPU modeset/framebuffer-handoff failure.
- Terascale 2 cards have legacy BIOS VBIOS only (no native UEFI GOP); the UEFI path runs on a firmware shim and the radeon KMS handoff blanks the display. Two mitigations: boot via the ISO's legacy BIOS El Torito entry (native VBIOS path), and ship `nomodeset radeon.modeset=0` in the kernel line so the appliance's text console never depends on GPU modesetting.
- Detection: black-after-GRUB on discrete AMD of this era is a modeset problem until proven otherwise. Test boot entries on target-class hardware early; QEMU std VGA proves the image logic, not the display path.
