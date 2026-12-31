# Colab build

Primary interface is the official Google Colab CLI (googlecolab/google-colab-cli), driven from the laptop terminal. Colab is a compiler/test runner only, not an appliance host, proxy, or network relay.

## Terminal flow

Authenticate once; `colab sessions` triggers Google OAuth on first use.

1. Push the exact revision to build: `git push origin main`. `make colab-build` refuses unpushed commits.
2. `make colab-build` provisions a fresh CPU VM, installs the pinned host packages, clones the pushed ref, runs the offline input checks and `colab/build.py` inside the kernel, streams package-level progress to the terminal, writes release artifacts to `/content/landisk-release` plus an `ARTIFACTS.txt` list, and keeps the session alive.
3. `make colab-fetch` downloads the ISO, SHA-256 checksum, build manifest and build log into `releases/`, then verifies the ISO checksum locally with `sha256sum -c`.
4. `make colab-status` shows progress any time: session state, the tail of the VM-side `build.log`, and whether final artifacts (`ARTIFACTS.txt`) exist yet. It downloads the log over the file-transfer channel, so it works even while the build kernel is busy. If `ARTIFACTS.txt` downloads, the build is complete and `make colab-fetch` is next.
5. `make colab-stop` releases the VM.

Overridable variables:

| Variable           | Default                   | Meaning                                              |
|--------------------|---------------------------|------------------------------------------------------|
| `COLAB_SESSION`    | `landisk-build`           | Colab CLI session name                               |
| `COLAB_JOBS`       | `2`                       | Buildroot per-package jobs; matches a 2-vCPU VM      |
| `COLAB_TIMEOUT`    | `1800`                    | Seconds of build silence tolerated; `0` disables    |
| `COLAB_EXPORT_DIR` | `/content/landisk-release`| Artifact directory on the VM                          |
| `RELEASE_DIR`      | `releases/`               | Local download destination                            |

The project URL comes from `project.git_url` in `sources.lock`. It must stay plain public HTTPS: the Colab VM holds no credentials.

## Browser fallback

`colab/build.ipynb` clones the repository and then runs the same on-VM script `colab/remote_build.py` (stages `bootstrap,build`), optionally exporting to Google Drive instead of the local disk. The notebook is not the primary flow.

Buildroot sources and compilation stay on the Colab VM's local filesystem for performance. Only release artifacts, checksums, manifest and logs leave the VM. A lost Colab VM must not lose source changes or be needed for runtime operation.
