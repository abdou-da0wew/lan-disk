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
