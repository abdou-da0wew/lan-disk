PROJECT_DIR := $(abspath .)
BUILDROOT_VERSION := 2026.11
BUILDROOT_COMMIT := fdd5941e9753447802dc5fdcd67da3fc31f86659
BUILDROOT_DIR ?= $(PROJECT_DIR)/.work/buildroot
OUTPUT_DIR ?= $(PROJECT_DIR)/.work/output
EXTERNAL := $(PROJECT_DIR)/buildroot-external
DEFCONFIG := landisk_x86_64_defconfig

.PHONY: help check fetch-buildroot configure build clean distclean

help:
	@echo "LanDisk targets:"
	@echo "  check           Validate scripts and notebook"
	@echo "  fetch-buildroot Fetch pinned Buildroot release"
	@echo "  configure       Load the LanDisk x86-64 defconfig"
	@echo "  build           Build inside the configured Linux VM"
	@echo "  clean           Remove Buildroot output objects"
	@echo "  distclean       Remove .work/"

check:
	python3 -m py_compile colab/build.py tests/check_build_inputs.py
	python3 tests/check_build_inputs.py
	python3 -m json.tool colab/build.ipynb >/dev/null
	sh -n buildroot-external/board/landisk/x86_64/post-image.sh

fetch-buildroot:
	@mkdir -p "$(PROJECT_DIR)/.work"
	@if test ! -d "$(BUILDROOT_DIR)/.git"; then git clone --depth 1 --branch "$(BUILDROOT_VERSION)" https://gitlab.com/buildroot.org/buildroot.git "$(BUILDROOT_DIR)"; fi
	@test "$$(git -C "$(BUILDROOT_DIR)" rev-parse HEAD)" = "$(BUILDROOT_COMMIT)" || (echo "Buildroot commit mismatch" >&2; exit 1)

configure: fetch-buildroot
	$(MAKE) -C "$(BUILDROOT_DIR)" O="$(OUTPUT_DIR)" BR2_EXTERNAL="$(EXTERNAL)" "$(DEFCONFIG)"

build: configure
	$(MAKE) -C "$(BUILDROOT_DIR)" O="$(OUTPUT_DIR)" BR2_EXTERNAL="$(EXTERNAL)"

clean:
	@if test -d "$(BUILDROOT_DIR)"; then $(MAKE) -C "$(BUILDROOT_DIR)" O="$(OUTPUT_DIR)" clean; fi

distclean:
	rm -rf "$(PROJECT_DIR)/.work"
