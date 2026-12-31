#!/bin/sh
set -eu

: "$BINARIES_DIR"

ISO_ROOT="$BINARIES_DIR/landisk-iso-root"
ISO_PATH="$BINARIES_DIR/landisk.iso"
REPORT_PATH="$BINARIES_DIR/landisk-iso-report.txt"

command -v grub-mkrescue >/dev/null 2>&1 || {
    echo "grub-mkrescue is required on the build host" >&2
    exit 1
}
command -v xorriso >/dev/null 2>&1 || {
    echo "xorriso is required on the build host" >&2
    exit 1
}

test -s "$BINARIES_DIR/bzImage"
test -s "$BINARIES_DIR/rootfs.cpio.gz"

rm -rf "$ISO_ROOT"
mkdir -p "$ISO_ROOT/boot/grub"
cp "$BINARIES_DIR/bzImage" "$ISO_ROOT/boot/vmlinuz"
cp "$BINARIES_DIR/rootfs.cpio.gz" "$ISO_ROOT/boot/initrd.img"
touch "$ISO_ROOT/boot/landisk.marker"
cp "$(dirname "$0")/grub.cfg" "$ISO_ROOT/boot/grub/grub.cfg"

grub-mkrescue --output="$ISO_PATH" "$ISO_ROOT"

xorriso \
    -indev "$ISO_PATH" \
    -report_el_torito plain \
    -report_system_area plain \
    > "$REPORT_PATH" 2>&1

grep -qi "El Torito" "$REPORT_PATH" || {
    echo "No El Torito boot catalog found in generated ISO" >&2
    exit 1
}

printf 'Created %s (%s bytes)\n' "$ISO_PATH" "$(wc -c < "$ISO_PATH")"
