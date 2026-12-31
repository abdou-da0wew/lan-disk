# LanDisk project lessons

Non-obvious facts discovered while building the appliance. Append entries with a date and keep them short.

## 2026-12-31 - Colab CLI kernel stdout and build timeouts
- `colab run` executes the uploaded script inside the Colab kernel, and `--timeout` counts silence on kernel output messages, not wall time.
- File-descriptor output of child processes (apt-get, git, make) never reaches the kernel stdout: only in-kernel `print()` is visible to the supervisor. `colab/remote_build.py` therefore runs `colab/build.py` and the input checks in-process with `runpy` instead of spawning them, and converts `SystemExit` to `RuntimeError` because an escaping `SystemExit` in-kernel can terminate the runtime.
- `colab/build.py` streams a bounded echo of logged commands (Buildroot `>>>` package headers, error lines, or one line every 10 seconds) while the complete output still goes to `build.log`. Without it, a one-to-two-hour Buildroot build is completely silent and `--timeout` kills the session mid-build.
- A timed-out `colab run --keep` leaves the session IDLE: the kernel stops executing and in-flight compilation is lost. On the first build, a clean reproducible run beats resuming half-built state; Buildroot `O=` trees do support incremental resume later.
- `colab ssh` from the laptop fails when the local ssh agent refuses the default identity or offers too many keys; `colab download`/`colab upload` do not use ssh and are unaffected.
