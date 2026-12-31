#!/usr/bin/env python3
"""Build LanDisk from pinned upstream sources in a disposable Linux VM."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.request
from collections import deque
from datetime import datetime, timezone
from pathlib import Path

BUILDROOT_VERSION = "2026.11"
BUILDROOT_COMMIT = "fdd5941e9753447802dc5fdcd67da3fc31f86659"
KERNEL_VERSION = "6.18.71"
KERNEL_ARCHIVE = f"linux-{KERNEL_VERSION}.tar.xz"
KERNEL_SHA256 = "d11c81147c62c5e79497a5b21c53e157cc76ffca768b677f52d8433664896536"
KERNEL_URL = f"https://cdn.kernel.org/pub/linux/kernel/v6.x/{KERNEL_ARCHIVE}"

PROJECT_ROOT = Path(__file__).resolve().parents[1]
WORK_ROOT = PROJECT_ROOT / ".work"
BUILDROOT_DIR = WORK_ROOT / "buildroot"
OUTPUT_DIR = WORK_ROOT / "output"
EXTERNAL_DIR = PROJECT_ROOT / "buildroot-external"
DEFCONFIG = "landisk_x86_64_defconfig"

# Logged commands echo a bounded subset of their output to stdout so
# supervisors (colab run) see liveness; the complete output stays in the log.
ECHO_INTERVAL_SECONDS = 10.0
FAILURE_TAIL_LINES = 40
DOWNLOAD_REPORT_BYTES = 16 * 1024 * 1024


def run(command: list[str], *, cwd: Path | None = None, log_path: Path | None = None, env: dict[str, str] | None = None) -> None:
    print("+", " ".join(command), flush=True)
    if log_path is None:
        subprocess.run(command, cwd=cwd, env=env, check=True)
        return

    log_path.parent.mkdir(parents=True, exist_ok=True)
    tail: deque[str] = deque(maxlen=FAILURE_TAIL_LINES)
    last_echo = 0.0
    with log_path.open("a", encoding="utf-8") as log_stream:
        process = subprocess.Popen(
            command,
            cwd=cwd,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            env=env,
        )
        assert process.stdout is not None
        for line in process.stdout:
            log_stream.write(line)
            tail.append(line)
            now = time.monotonic()
            is_step_header = line.startswith(">>>")
            is_error = "error" in line.lower()
            if is_step_header or is_error or (now - last_echo) >= ECHO_INTERVAL_SECONDS:
                print(line, end="", flush=True)
                last_echo = now
        returncode = process.wait()
    if returncode:
        print(f"Command failed with exit code {returncode}; last {FAILURE_TAIL_LINES} log lines:", flush=True)
        print("".join(tail), end="", flush=True)
        raise subprocess.CalledProcessError(returncode, command)


def git(*args: str, cwd: Path) -> str:
    return subprocess.check_output(["git", *args], cwd=cwd, text=True).strip()


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def ensure_buildroot() -> None:
    WORK_ROOT.mkdir(parents=True, exist_ok=True)
    if not (BUILDROOT_DIR / ".git").exists():
        run([
            "git",
            "clone",
            "--depth",
            "1",
            "--branch",
            BUILDROOT_VERSION,
            "https://gitlab.com/buildroot.org/buildroot.git",
            str(BUILDROOT_DIR),
        ])

    # The release branch can advance past the pinned commit after the tag;
    # check out the exact pin instead of trusting the branch tip.
    try:
        run(["git", "-C", str(BUILDROOT_DIR), "fetch", "--depth", "1", "origin", BUILDROOT_COMMIT])
    except subprocess.CalledProcessError:
        run(["git", "-C", str(BUILDROOT_DIR), "fetch", "origin", BUILDROOT_COMMIT])
    run(["git", "-C", str(BUILDROOT_DIR), "checkout", "--force", "--quiet", BUILDROOT_COMMIT])

    actual_commit = git("rev-parse", "HEAD", cwd=BUILDROOT_DIR)
    if actual_commit != BUILDROOT_COMMIT:
        raise SystemExit(
            f"Buildroot source mismatch: expected {BUILDROOT_COMMIT}, got {actual_commit}"
        )


def ensure_kernel_archive() -> Path:
    download_dir = BUILDROOT_DIR / "dl"
    download_dir.mkdir(parents=True, exist_ok=True)
    archive = download_dir / KERNEL_ARCHIVE

    if archive.exists() and sha256(archive) == KERNEL_SHA256:
        print(f"Verified cached kernel source: {archive}")
        return archive

    archive.unlink(missing_ok=True)
    temporary = archive.with_suffix(archive.suffix + ".part")
    temporary.unlink(missing_ok=True)
    print(f"Downloading pinned Linux source: {KERNEL_URL}")
    reported = 0

    def report_progress(count: int, block_size: int, total_size: int) -> None:
        nonlocal reported
        downloaded = count * block_size
        if downloaded - reported >= DOWNLOAD_REPORT_BYTES:
            reported = downloaded
            print(f"  downloaded {downloaded // (1024 * 1024)} of {total_size // (1024 * 1024)} MiB", flush=True)

    urllib.request.urlretrieve(KERNEL_URL, temporary, reporthook=report_progress)

    actual_hash = sha256(temporary)
    if actual_hash != KERNEL_SHA256:
        temporary.unlink(missing_ok=True)
        raise SystemExit(
            f"Linux source hash mismatch: expected {KERNEL_SHA256}, got {actual_hash}"
        )

    temporary.replace(archive)
    print(f"Verified Linux {KERNEL_VERSION}: SHA256 {actual_hash}")
    return archive


def set_build_jobs(config_path: Path, jobs: int) -> None:
    lines = config_path.read_text(encoding="utf-8").splitlines()
    replacement = f"BR2_JLEVEL={jobs}"
    found = False
    output: list[str] = []

    for line in lines:
        if line.startswith("BR2_JLEVEL=") or line == "# BR2_JLEVEL is not set":
            output.append(replacement)
            found = True
        else:
            output.append(line)

    if not found:
        output.append(replacement)

    config_path.write_text("\n".join(output) + "\n", encoding="utf-8")


def main() -> int:
    # Line-buffer stdout when it is a pipe (subprocess mode); kernel-managed
    # streams handle their own flushing and may not support reconfigure.
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(line_buffering=True)
        except AttributeError:
            pass
    parser = argparse.ArgumentParser()
    parser.add_argument("--jobs", type=int, default=2)
    parser.add_argument("--export-dir", type=Path, default=Path("/content/landisk-release"))
    parser.add_argument("--clean", action="store_true")
    args = parser.parse_args()

    if not 1 <= args.jobs <= 8:
        parser.error("--jobs must be between 1 and 8")
    if not (EXTERNAL_DIR / "external.desc").is_file():
        raise SystemExit("LanDisk Buildroot external tree is missing")
    if not (EXTERNAL_DIR / "configs" / DEFCONFIG).is_file():
        raise SystemExit(f"Missing {DEFCONFIG}; the live image configuration is not ready")
    nbd_patch = EXTERNAL_DIR / "patches/nbd/3.26.1/0001-require-client-certificate.patch"
    if not nbd_patch.is_file():
        raise SystemExit("Missing mandatory NBD client-certificate patch")

    if git("status", "--porcelain", cwd=PROJECT_ROOT):
        raise SystemExit("Refusing to build a dirty Git checkout. Commit or discard changes first.")

    ensure_buildroot()
    ensure_kernel_archive()

    args.export_dir.mkdir(parents=True, exist_ok=True)
    log_path = args.export_dir / "build.log"
    log_path.unlink(missing_ok=True)

    if args.clean:
        shutil.rmtree(OUTPUT_DIR, ignore_errors=True)

    common = [
        "make",
        "-C",
        str(BUILDROOT_DIR),
        f"O={OUTPUT_DIR}",
        f"BR2_EXTERNAL={EXTERNAL_DIR}",
    ]

    environment = os.environ.copy()
    environment.update({"LC_ALL": "C", "TZ": "UTC", "SOURCE_DATE_EPOCH": git("show", "-s", "--format=%ct", "HEAD", cwd=PROJECT_ROOT)})
    print("Source Git commit:", git("rev-parse", "HEAD", cwd=PROJECT_ROOT))
    print("Buildroot commit:", BUILDROOT_COMMIT)
    print("Linux source:", KERNEL_VERSION, KERNEL_SHA256)

    run([*common, DEFCONFIG], log_path=log_path, env=environment)
    set_build_jobs(OUTPUT_DIR / ".config", args.jobs)
    run([*common, "olddefconfig"], log_path=log_path, env=environment)

    # Buildroot parallelizes packages through BR2_JLEVEL. Top-level make -jN
    # is experimental and intentionally not used.
    run(common, log_path=log_path, env=environment)
    run([*common, "legal-info"], log_path=log_path, env=environment)

    nbd_build = OUTPUT_DIR / "build" / "nbd-3.26.1"
    nbd_config = nbd_build / "config.h"
    nbd_source = nbd_build / "nbd-server.c"
    nbd_binary = OUTPUT_DIR / "target/usr/bin/nbd-server"
    if not nbd_config.is_file() or "#define HAVE_GNUTLS 1" not in nbd_config.read_text(encoding="utf-8", errors="replace"):
        raise SystemExit("NBD was not built with GnuTLS (expected HAVE_GNUTLS=1)")
    if not nbd_source.is_file() or "GNUTLS_CERT_REQUIRE" not in nbd_source.read_text(encoding="utf-8", errors="replace"):
        raise SystemExit("The mandatory NBD client-certificate patch was not applied")
    if not nbd_binary.is_file():
        raise SystemExit("NBD server binary is missing from the target root filesystem")

    image_path = OUTPUT_DIR / "images" / "landisk.iso"
    report_path = OUTPUT_DIR / "images" / "landisk-iso-report.txt"
    if not image_path.is_file() or image_path.stat().st_size < 1024 * 1024:
        raise SystemExit("Expected a non-empty output/images/landisk.iso")
    if not report_path.is_file():
        raise SystemExit("Missing xorriso boot report; ISO verification did not run")

    report = report_path.read_text(encoding="utf-8", errors="replace")
    if "El Torito" not in report and "El Torito catalog" not in report:
        raise SystemExit("xorriso report contains no El Torito boot catalog")

    project_commit = git("rev-parse", "HEAD", cwd=PROJECT_ROOT)
    release_name = f"landisk-{BUILDROOT_VERSION}-linux-{KERNEL_VERSION}-{project_commit[:12]}.iso"
    release_image = args.export_dir / release_name
    shutil.copy2(image_path, release_image)

    digest = sha256(release_image)
    (args.export_dir / f"{release_name}.sha256").write_text(
        f"{digest}  {release_name}\n",
        encoding="utf-8",
    )

    manifest = {
        "product": "LanDisk",
        "project_commit": project_commit,
        "buildroot_version": BUILDROOT_VERSION,
        "buildroot_commit": BUILDROOT_COMMIT,
        "linux_version": KERNEL_VERSION,
        "linux_sha256": KERNEL_SHA256,
        "nbd_version": "3.26.1",
        "dhcpcd_version": "10.5.2",
        "release_image": release_name,
        "release_sha256": digest,
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "jobs_per_package": args.jobs,
        "iso_bytes": release_image.stat().st_size,
    }
    (args.export_dir / "build-manifest.json").write_text(
        json.dumps(manifest, indent=2) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(manifest, indent=2))
    print(f"Release artifacts: {args.export_dir}")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except subprocess.CalledProcessError as error:
        print(f"Build command failed ({error.returncode}): {error.cmd}", file=sys.stderr)
        raise
