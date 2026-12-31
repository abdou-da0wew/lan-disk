PROJECT_DIR := $(abspath .)
BUILDROOT_VERSION := 2026.11
BUILDROOT_COMMIT := fdd5941e9753447802dc5fdcd67da3fc31f86659
BUILDROOT_DIR ?= $(PROJECT_DIR)/.work/buildroot
OUTPUT_DIR ?= $(PROJECT_DIR)/.work/output
EXTERNAL := $(PROJECT_DIR)/buildroot-external
DEFCONFIG := landisk_x86_64_defconfig

.PHONY: help check fetch-buildroot configure build clean distclean \
	colab-verify colab-build colab-fetch colab-status colab-stop

# Official Google Colab CLI build flow. See colab/README.md.
GIT_REMOTE_URL := $(shell sed -n 's/^project\.git_url=//p' sources.lock)
COLAB_SESSION ?= landisk-build
COLAB_JOBS ?= 2
COLAB_TIMEOUT ?= 1800
COLAB_EXPORT_DIR ?= /content/landisk-release
RELEASE_DIR ?= $(PROJECT_DIR)/releases

help:
	@echo "LanDisk targets:"
	@echo "  check           Validate scripts and notebook"
	@echo "  fetch-buildroot Fetch pinned Buildroot release"
	@echo "  configure       Load the LanDisk x86-64 defconfig"
	@echo "  build           Build locally with the configured Buildroot tree"
	@echo "  colab-build     Build the ISO on a fresh Colab VM (requires a pushed HEAD)"
	@echo "  colab-fetch     Download release artifacts into releases/ and verify SHA-256"
	@echo "  colab-status    Show build progress from the VM build.log"
	@echo "  colab-stop      Release the Colab build session"
	@echo "  clean           Remove Buildroot output objects"
	@echo "  distclean       Remove .work/"

check:
	python3 -m py_compile colab/build.py colab/remote_build.py tests/check_build_inputs.py
	python3 tests/check_build_inputs.py
	python3 -m json.tool colab/build.ipynb >/dev/null
	sh -n buildroot-external/board/landisk/x86_64/post-image.sh

fetch-buildroot:
	@mkdir -p "$(PROJECT_DIR)/.work"
	@if test ! -d "$(BUILDROOT_DIR)/.git"; then git clone --depth 1 --branch "$(BUILDROOT_VERSION)" https://gitlab.com/buildroot.org/buildroot.git "$(BUILDROOT_DIR)"; fi
	@git -C "$(BUILDROOT_DIR)" fetch --depth 1 origin "$(BUILDROOT_COMMIT)" 2>/dev/null || git -C "$(BUILDROOT_DIR)" fetch origin "$(BUILDROOT_COMMIT)"
	@git -C "$(BUILDROOT_DIR)" checkout --force --quiet "$(BUILDROOT_COMMIT)"
	@test "$$(git -C "$(BUILDROOT_DIR)" rev-parse HEAD)" = "$(BUILDROOT_COMMIT)" || (echo "Buildroot commit mismatch" >&2; exit 1)

configure: fetch-buildroot
	$(MAKE) -C "$(BUILDROOT_DIR)" O="$(OUTPUT_DIR)" BR2_EXTERNAL="$(EXTERNAL)" "$(DEFCONFIG)"

build: configure
	$(MAKE) -C "$(BUILDROOT_DIR)" O="$(OUTPUT_DIR)" BR2_EXTERNAL="$(EXTERNAL)"

colab-verify:
	@test -n "$(GIT_REMOTE_URL)" || (echo "project.git_url is missing from sources.lock" >&2; exit 1)
	@git remote get-url origin >/dev/null 2>&1 || (echo "No origin remote configured" >&2; exit 1)
	@git fetch origin main
	@test "$$(git rev-parse HEAD)" = "$$(git rev-parse origin/main)" || (echo "Local HEAD is not pushed to origin/main. Run: git push origin main" >&2; exit 1)

colab-build: colab-verify
	colab run --session "$(COLAB_SESSION)" --keep --timeout "$(COLAB_TIMEOUT)" \
		colab/remote_build.py \
		--git-url "$(GIT_REMOTE_URL)" \
		--jobs "$(COLAB_JOBS)" \
		--export-dir "$(COLAB_EXPORT_DIR)"

colab-fetch:
	@mkdir -p "$(RELEASE_DIR)"
	colab download -s "$(COLAB_SESSION)" "$(COLAB_EXPORT_DIR)/ARTIFACTS.txt" "$(RELEASE_DIR)/ARTIFACTS.txt"
	@while read -r name; do \
		test -n "$$name" || continue; \
		colab download -s "$(COLAB_SESSION)" "$(COLAB_EXPORT_DIR)/$$name" "$(RELEASE_DIR)/$$name"; \
	done < "$(RELEASE_DIR)/ARTIFACTS.txt"
	@rm -f "$(RELEASE_DIR)/ARTIFACTS.txt"
	cd "$(RELEASE_DIR)" && sha256sum -c landisk-*.iso.sha256

colab-status:
	@colab status -s "$(COLAB_SESSION)" 2>/dev/null | tail -2
	@colab download -s "$(COLAB_SESSION)" "$(COLAB_EXPORT_DIR)/build.log" /tmp/landisk-build.log >/dev/null 2>&1 && { echo "--- build.log tail ---"; tail -15 /tmp/landisk-build.log; } || echo "build.log not available yet"
	@colab download -s "$(COLAB_SESSION)" "$(COLAB_EXPORT_DIR)/ARTIFACTS.txt" /tmp/landisk-artifacts.txt >/dev/null 2>&1 && { echo "BUILD COMPLETE, artifacts:"; cat /tmp/landisk-artifacts.txt; } || echo "artifacts not ready yet"

colab-stop:
	colab stop -s "$(COLAB_SESSION)"

clean:
	@if test -d "$(BUILDROOT_DIR)"; then $(MAKE) -C "$(BUILDROOT_DIR)" O="$(OUTPUT_DIR)" clean; fi

distclean:
	rm -rf "$(PROJECT_DIR)/.work"
