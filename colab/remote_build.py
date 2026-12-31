#!/usr/bin/env python3
"""LanDisk on-VM build entry point for Google Colab.

Executed on a freshly provisioned Colab VM, either through the official
Colab CLI (colab run colab/remote_build.py ...) or from colab/build.ipynb.

Stages:
    bootstrap  install the pinned host build packages
    clone      fetch the project repository at the requested revision
    build      run the offline input checks and colab/build.py

The script never handles credentials: the project repository must be
reachable over plain HTTPS without authentication.
"""
from __future__ import annotations

import argparse
import json
import os
import pathlib
import runpy
import shutil
import subprocess
import sys

VM_CONTENT_DIR = pathlib.Path("/content")
PROJECT_DIR = VM_CONTENT_DIR / "lan-disk"
DEFAULT_EXPORT_DIR = VM_CONTENT_DIR / "landisk-release"
ARTIFACT_LIST_NAME = "ARTIFACTS.txt"

# Host packages required by Buildroot, the ISO assembly and the QEMU boot
# verification steps. Single source of truth for both the CLI flow and the
# notebook fallback; do not duplicate this list elsewhere.
APT_PACKAGES = (
    "build-essential",
    "bc",
    "bison",
    "flex",
    "cpio",
    "file",
    "rsync",
    "wget",
    "unzip",
    "xz-utils",
    "git",
    "python3",
    "perl",
    "patch",
    "gawk",
    "libelf-dev",
    "libncurses-dev",
    "libssl-dev",
    "qemu-system-x86",
    "ovmf",
    "xorriso",
    "grub-common",
    "grub-pc-bin",
    "grub-efi-amd64-bin",
    "mtools",
    "dosfstools",
)

VALID_STAGES = ("bootstrap", "clone", "build")


def run(command: list[str], *, cwd: pathlib.Path | None = None, env: dict[str, str] | None = None) -> None:
    print("+", " ".join(str(part) for part in command), flush=True)
    subprocess.run([str(part) for part in command], cwd=cwd, check=True, env=env)


def fail(message: str) -> None:
    """Raise RuntimeError instead of SystemExit.

    This file also executes inside a Colab kernel, where an escaping
    SystemExit can terminate the whole runtime instead of one command.
    """
    raise RuntimeError(message)


def run_python_in_kernel(script: pathlib.Path, argv: list[str]) -> None:
    """Execute a project script inside the running kernel.

    File-descriptor output of child processes never reaches the kernel
    stdout that `colab run` streams, so build entry points must run
    in-process for their progress to be visible to the supervisor.
    """
    original_argv = sys.argv
    try:
        sys.argv = [str(script), *argv]
        runpy.run_path(str(script), run_name="__main__")
    except SystemExit as error:
        if error.code not in (None, 0):
            raise RuntimeError(f"{script.name} failed with exit code {error.code}") from error
    finally:
        sys.argv = original_argv


def validate_git_url(url: str) -> None:
    """Reject anything that is not plain, credential-free HTTPS."""
    if not url.startswith("https://"):
        fail(f"Refusing non-HTTPS project URL: {url}")
    if "@" in url or " " in url:
        fail("Project URL must not embed credentials or whitespace")


def stage_bootstrap() -> None:
    print("CPUs:", os.cpu_count(), flush=True)
    run(["df", "-h", str(VM_CONTENT_DIR)])
    apt_env = dict(os.environ)
    apt_env["DEBIAN_FRONTEND"] = "noninteractive"
    run(["apt-get", "update"], env=apt_env)
    run(["apt-get", "install", "-y", "--no-install-recommends", *APT_PACKAGES], env=apt_env)


def stage_clone(git_url: str, ref: str, commit: str | None) -> None:
    validate_git_url(git_url)
    if PROJECT_DIR.exists():
        shutil.rmtree(PROJECT_DIR)
    run(["git", "clone", "--depth", "1", "--branch", ref, git_url, str(PROJECT_DIR)])
    if commit:
        run(["git", "fetch", "--depth", "1", "origin", commit], cwd=PROJECT_DIR)
        run(["git", "checkout", commit], cwd=PROJECT_DIR)
    head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=PROJECT_DIR, text=True).strip()
    print("Building project commit:", head, flush=True)


def stage_build(jobs: int, export_dir: pathlib.Path) -> None:
    build_script = PROJECT_DIR / "colab" / "build.py"
    check_script = PROJECT_DIR / "tests" / "check_build_inputs.py"
    if not build_script.is_file():
        fail("Project checkout is missing colab/build.py; run the clone stage first")
    if not check_script.is_file():
        fail("Project checkout is missing tests/check_build_inputs.py")

    run_python_in_kernel(check_script, [])
    export_dir.mkdir(parents=True, exist_ok=True)
    run_python_in_kernel(build_script, ["--jobs", str(jobs), "--export-dir", str(export_dir)])

    manifest_path = export_dir / "build-manifest.json"
    if not manifest_path.is_file():
        fail("build-manifest.json is missing; the build did not complete")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    artifacts = [
        manifest["release_image"],
        manifest["release_image"] + ".sha256",
        "build-manifest.json",
        "build.log",
    ]
    missing = [name for name in artifacts if not (export_dir / name).is_file()]
    if missing:
        fail(f"Missing release artifacts: {', '.join(missing)}")
    (export_dir / ARTIFACT_LIST_NAME).write_text("\n".join(artifacts) + "\n", encoding="utf-8")
    print("Release artifacts:")
    for name in artifacts:
        print(f"  {name} {(export_dir / name).stat().st_size} bytes", flush=True)


def main() -> None:
    parser = argparse.ArgumentParser(description="Build LanDisk on a Colab VM.")
    parser.add_argument("--git-url", required=True, help="Public HTTPS clone URL of the LanDisk repository")
    parser.add_argument("--ref", default="main", help="Branch or tag to clone")
    parser.add_argument("--commit", default=None, help="Exact commit to check out after cloning")
    parser.add_argument("--jobs", type=int, default=2, help="Buildroot per-package jobs (1-8)")
    parser.add_argument("--export-dir", type=pathlib.Path, default=DEFAULT_EXPORT_DIR)
    parser.add_argument(
        "--stage",
        default="bootstrap,clone,build",
        help="Comma-separated stages to run: bootstrap,clone,build",
    )
    args = parser.parse_args()

    if not 1 <= args.jobs <= 8:
        parser.error("--jobs must be between 1 and 8")
    stages = [part.strip() for part in args.stage.split(",") if part.strip()]
    invalid = [name for name in stages if name not in VALID_STAGES]
    if invalid:
        parser.error(f"Unknown stages: {', '.join(invalid)}")
    if "clone" in stages or "build" in stages:
        validate_git_url(args.git_url)

    print("Building LanDisk on a Colab VM; stages:", ", ".join(stages), flush=True)
    if "bootstrap" in stages:
        stage_bootstrap()
    if "clone" in stages:
        stage_clone(args.git_url, args.ref, args.commit)
    if "build" in stages:
        stage_build(args.jobs, args.export_dir)


# This file runs both as a real process (notebook fallback spawns it with
# sys.executable) and inside a Colab kernel (colab run executes the file
# content directly), so the entry point is not gated on __name__.
main()
