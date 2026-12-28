#!/usr/bin/env bash
set -euo pipefail

: "${SOURCE_REPOSITORY:?Set SOURCE_REPOSITORY to an HTTPS GitHub URL}"
: "${SOURCE_REF:=main}"
: "${PROFILE:?Set PROFILE to Sonic1, Sonic2, Sonic3, or Sonic3K}"
: "${BUILD_SCRIPT:=build.lua}"
: "${OUTPUT_DIR:=/workspace/output}"

case "$SOURCE_REPOSITORY" in
  https://github.com/*) ;;
  *) echo "Only HTTPS GitHub repositories are accepted." >&2; exit 2 ;;
esac
case "$PROFILE" in
  Sonic1|Sonic2|Sonic3|Sonic3K) ;;
  *) echo "Unsupported PROFILE: $PROFILE" >&2; exit 2 ;;
esac
case "$BUILD_SCRIPT" in
  *.lua) ;;
  *) echo "BUILD_SCRIPT must be a Lua script." >&2; exit 2 ;;
esac

mkdir -p "$OUTPUT_DIR"
git clone --depth 1 --branch "$SOURCE_REF" "$SOURCE_REPOSITORY" /workspace/source
git -C /workspace/source rev-parse HEAD | tee "$OUTPUT_DIR/source-commit.txt"
cd /workspace/source
test -f "$BUILD_SCRIPT" || { echo "Build script not found: $BUILD_SCRIPT" >&2; exit 2; }
echo "Profile: $PROFILE"
echo "Starting build via $BUILD_SCRIPT"
lua "$BUILD_SCRIPT" 2>&1 | tee "$OUTPUT_DIR/build.log"

find /workspace/source -type f -iname '*.bin' -size +0c -exec cp --parents {} "$OUTPUT_DIR/" \;
if ! find "$OUTPUT_DIR" -type f -iname '*.bin' | grep -q .; then
  echo "Build script completed, but no ROM .bin was detected." | tee -a "$OUTPUT_DIR/build.log"
  exit 3
fi
