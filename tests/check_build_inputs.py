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
    builder = read("colab/build.py")
    notebook = json.loads(read("colab/build.ipynb"))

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
    assert notebook["nbformat"] == 4 and len(notebook["cells"]) >= 4
    assert "BR2_JLEVEL" in builder
    assert "Top-level make -jN" in builder
    print("LanDisk build-input checks passed.")


if __name__ == "__main__":
    main()
