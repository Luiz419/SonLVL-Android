#!/usr/bin/env bash
set -euo pipefail

: "${SOURCE_REPOSITORY:?Set SOURCE_REPOSITORY to an HTTPS GitHub URL}"
: "${SOURCE_REF:=main}"
: "${PROFILE:?Set PROFILE to Sonic1, Sonic2, Sonic3, or Sonic3K}"
: "${BUILD_SCRIPT:=build.lua}"
: "${OUTPUT_DIR:=/workspace/output}"

if [[ ! "$SOURCE_REPOSITORY" =~ ^https://github\.com/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+(\.git)?$ ]]; then
  echo "Only public GitHub repository URLs are accepted." >&2
  exit 2
fi
case "$PROFILE" in
  Sonic1|Sonic2|Sonic3|Sonic3K) ;;
  *) echo "Unsupported PROFILE: $PROFILE" >&2; exit 2 ;;
esac
case "$BUILD_SCRIPT" in
  *.lua) ;;
  *) echo "BUILD_SCRIPT must be a Lua script." >&2; exit 2 ;;
esac
if [[ "$BUILD_SCRIPT" = /* || "$BUILD_SCRIPT" == *".."* ]]; then
  echo "BUILD_SCRIPT must be a relative path inside the source checkout." >&2
  exit 2
fi

mkdir -p "$OUTPUT_DIR"
git init /workspace/source
git -C /workspace/source remote add origin "$SOURCE_REPOSITORY"
git -C /workspace/source fetch --depth 1 origin "$SOURCE_REF"
git -C /workspace/source checkout --detach FETCH_HEAD
git -C /workspace/source rev-parse HEAD | tee "$OUTPUT_DIR/source-commit.txt"
git -C /workspace/source submodule update --init --recursive

cd /workspace/source
test -f "$BUILD_SCRIPT" || { echo "Build script not found: $BUILD_SCRIPT" >&2; exit 2; }
echo "Profile: $PROFILE"
echo "Source commit: $(git rev-parse HEAD)"
echo "Starting build with Lua 5.3: $BUILD_SCRIPT"
lua5.3 "$BUILD_SCRIPT" 2>&1 | tee "$OUTPUT_DIR/build.log"

find /workspace/source -type f -iname '*.bin' -size +0c -print0 |
  while IFS= read -r -d '' file; do
    mkdir -p "$OUTPUT_DIR/$(dirname "${file#/workspace/source/}")"
    cp "$file" "$OUTPUT_DIR/${file#/workspace/source/}"
  done

if ! find "$OUTPUT_DIR" -type f -iname '*.bin' -size +0c | grep -q .; then
  echo "Build completed without a non-empty ROM .bin output." | tee -a "$OUTPUT_DIR/build.log"
  exit 3
fi
