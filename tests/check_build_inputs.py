#!/usr/bin/env python3
"""Fast offline checks for the pinned LanDisk build inputs."""
from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def read(relative: str) -> str:
    return (ROOT / relative).read_text(encoding="utf-8")


def main() -> None:
    lock = read("sources.lock")
    defconfig = read("buildroot-external/configs/landisk_x86_64_defconfig")
    external_mk = read("buildroot-external/external.mk")
    patch = read("buildroot-external/patches/nbd/3.26.1/0001-require-client-certificate.patch")
    kernel_hash = read("buildroot-external/patches/linux/6.18.71/linux.hash")
    headers_hash = read("buildroot-external/patches/linux-headers/6.18.71/linux-headers.hash")
    builder = read("colab/build.py")
    notebook_raw = read("colab/build.ipynb")
    notebook = json.loads(notebook_raw)
    remote = read("colab/remote_build.py")
    makefile = read("Makefile")
    gitignore = read(".gitignore")

    git_url = "https://github.com/abdou-da0wew/lan-disk.git"
    assert f"project.git_url={git_url}" in lock
    assert "project.ref=main" in lock
    assert "@" not in git_url, "project URL must not embed credentials"
    assert git_url in notebook_raw, "notebook PROJECT_GIT_URL drifted from sources.lock"
    for package in (
        "build-essential",
        "bison",
        "flex",
        "cpio",
        "rsync",
        "gawk",
        "libelf-dev",
        "libncurses-dev",
        "libssl-dev",
        "qemu-system-x86",
        "ovmf",
        "xorriso",
        "grub-pc-bin",
        "grub-efi-amd64-bin",
        "mtools",
        "dosfstools",
        "git",
    ):
        assert package in remote, f"Colab payload missing apt package: {package}"
    assert "def validate_git_url" in remote
    assert "check_build_inputs.py" in remote
    assert "colab" in remote and "build.py" in remote
    assert "ARTIFACTS.txt" in remote
    assert "runpy" in remote and "run_path" in remote
    assert "def run_python_in_kernel" in remote
    assert "ECHO_INTERVAL_SECONDS" in builder
    assert "reporthook" in builder
    assert "colab-build" in makefile
    assert "colab-fetch" in makefile
    assert "colab-stop" in makefile
    assert "--keep" in makefile
    assert "sha256sum -c" in makefile
    assert "releases/" in gitignore

    assert "buildroot.commit=fdd5941e9753447802dc5fdcd67da3fc31f86659" in lock
    assert "linux.version=6.18.71" in lock
    assert "d11c81147c62c5e79497a5b21c53e157cc76ffca768b677f52d8433664896536" in lock
    assert "nbd.version=3.26.1" in lock
    assert "nbd.tls.client_cert=GNUTLS_CERT_REQUIRE" in lock
    assert "NBD_CONF_OPTS += --with-gnutls" in external_mk
    assert "NBD_DEPENDENCIES += gnutls" in external_mk
    assert "BR2_PACKAGE_GNUTLS=y" in defconfig
    assert "BR2_TARGET_ROOTFS_CPIO=y" in defconfig
    assert "BR2_TARGET_ROOTFS_CPIO_GZIP=y" in defconfig
    assert "GNUTLS_CERT_REQUEST" in patch
    assert "GNUTLS_CERT_REQUIRE" in patch
    assert "HAVE_GNUTLS 1" in builder
    assert "GNUTLS_CERT_REQUIRE" in builder
    assert re.search(r"^sha256 [0-9a-f]{64} linux-6\.18\.71\.tar\.xz$", kernel_hash, re.M)
    # linux and linux-headers are separate Buildroot packages sharing one
    # tarball; BR2_DOWNLOAD_FORCE_CHECK_HASHES requires a hash file per
    # package RAWNAME, keyed by patches/<pkg>/<version>/<pkg>.hash.
    assert headers_hash == kernel_hash
    # dhcpcd 10.5.2 only honours ia_na inside an interface block; a global
    # ia_na logs "IA with IAID must belong in an interface block" and the
    # DHCPv6 IA_NA is never requested. Interface names are predictable
    # (enp0s3), so the block must use the fnmatch pattern '*'.
    dhcpcd_conf = read(
        "buildroot-external/board/landisk/x86_64/rootfs-overlay/etc/dhcpcd.conf"
    )
    conf_lines = [
        line.strip()
        for line in dhcpcd_conf.splitlines()
        if line.strip() and not line.strip().startswith("#")
    ]
    assert "interface *" in conf_lines
    iface_index = conf_lines.index("interface *")
    assert any(
        line.startswith("ia_na") for line in conf_lines[iface_index + 1 :]
    )
    assert not any(line.startswith("ia_na") for line in conf_lines[:iface_index])
    # denyinterfaces is global-only: placed after the interface block it is
    # parsed as interface-scoped and ignored, leaving dhcpcd to spam BPF
    # errors on sit0 and IAID conflicts on lo.
    assert "denyinterfaces lo sit0" in conf_lines
    assert conf_lines.index("denyinterfaces lo sit0") < iface_index
    # Terascale 2 Radeon (HD 5000/6000) + Sandy Bridge target hardware goes
    # black after GRUB when the kernel modesets the GPU. The appliance
    # needs only a text console, so KMS stays off in the boot entry.
    grub_cfg = read("buildroot-external/board/landisk/x86_64/grub.cfg")
    assert "nomodeset" in grub_cfg
    assert "radeon.modeset=0" in grub_cfg
    assert notebook["nbformat"] == 4 and len(notebook["cells"]) >= 4
    assert "BR2_JLEVEL" in builder
    assert "Top-level make -jN" in builder
    print("LanDisk build-input checks passed.")


if __name__ == "__main__":
    main()
