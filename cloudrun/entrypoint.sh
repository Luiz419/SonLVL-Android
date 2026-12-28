#!/usr/bin/env bash
set -euo pipefail

: "${PROFILE:?Set PROFILE to Sonic1, Sonic2, Sonic3, SonicSK, or Sonic3K}"
: "${OUTPUT_DIR:=/workspace/output}"
: "${SOURCE_REF:=master}"

# Map each supported target to the official disassembly repository and canonical
# upstream build script/output. SOURCE_REPOSITORY may override this for forks.
case "$PROFILE" in
  Sonic1) DEFAULT_REPOSITORY="https://github.com/sonicretro/s1disasm"; BUILD_SCRIPT="${BUILD_SCRIPT:-build.lua}"; EXPECTED_ROM="" ;;
  Sonic2) DEFAULT_REPOSITORY="https://github.com/sonicretro/s2disasm"; BUILD_SCRIPT="${BUILD_SCRIPT:-build.lua}"; EXPECTED_ROM="s2built.bin" ;;
  Sonic3) DEFAULT_REPOSITORY="https://github.com/sonicretro/skdisasm"; BUILD_SCRIPT="${BUILD_SCRIPT:-buildS3.lua}"; EXPECTED_ROM="s3built.bin" ;;
  SonicSK) DEFAULT_REPOSITORY="https://github.com/sonicretro/skdisasm"; BUILD_SCRIPT="${BUILD_SCRIPT:-buildSK.lua}"; EXPECTED_ROM="skbuilt.bin" ;;
  Sonic3K) DEFAULT_REPOSITORY="https://github.com/sonicretro/skdisasm"; BUILD_SCRIPT="${BUILD_SCRIPT:-buildS3Complete.lua}"; EXPECTED_ROM="sonic3k.bin" ;;
  *) echo "Unsupported PROFILE: $PROFILE" >&2; exit 2 ;;
esac
SOURCE_REPOSITORY="${SOURCE_REPOSITORY:-$DEFAULT_REPOSITORY}"

if [[ ! "$SOURCE_REPOSITORY" =~ ^https://github\.com/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+(\.git)?$ ]]; then
  echo "Only public GitHub repository URLs are accepted." >&2
  exit 2
fi
case "$BUILD_SCRIPT" in *.lua) ;; *) echo "BUILD_SCRIPT must be a Lua script." >&2; exit 2 ;; esac
if [[ "$BUILD_SCRIPT" = /* || "$BUILD_SCRIPT" == *".."* ]]; then
  echo "BUILD_SCRIPT must be a relative path inside the source checkout." >&2
  exit 2
fi

mkdir -p "$OUTPUT_DIR"
rm -rf /workspace/source
git init /workspace/source
git -C /workspace/source remote add origin "$SOURCE_REPOSITORY"
git -C /workspace/source fetch --depth 1 origin "$SOURCE_REF"
git -C /workspace/source checkout --detach FETCH_HEAD
git -C /workspace/source rev-parse HEAD | tee "$OUTPUT_DIR/source-commit.txt"
git -C /workspace/source submodule update --init --recursive

cd /workspace/source
test -f "$BUILD_SCRIPT" || { echo "Build script not found: $BUILD_SCRIPT" >&2; exit 2; }
export BUILD_TOOLS_DIR="${BUILD_TOOLS_DIR:-build_tools}"
LUA_BIN="lua5.3"

case "$PROFILE" in
  Sonic2|Sonic3|SonicSK|Sonic3K)
    if [[ "$(uname -m)" != "x86_64" ]]; then
      echo "Upstream Linux tool bundles require x86_64; detected $(uname -m)." >&2
      exit 2
    fi
    for tool in asl p2bin; do
      tool_path="$BUILD_TOOLS_DIR/Linux-x86_64/$tool"
      if [[ ! -x "$tool_path" ]]; then
        echo "Required upstream tool missing/not executable: $tool_path" >&2
        echo "The source ref must include the upstream Linux-x86_64 build_tools bundle." >&2
        exit 2
      fi
      if ! file "$tool_path" | grep -q 'ELF 64-bit'; then
        echo "Tool is not a 64-bit Linux executable: $tool_path" >&2
        exit 2
      fi
      if ! ldd "$tool_path" 2>&1 | grep -q 'not found'; then :; else
        echo "Native dependencies missing for $tool_path:" >&2
        ldd "$tool_path" >&2
        exit 2
      fi
    done
    ;;
esac

echo "Profile: $PROFILE"
echo "Source repository: $SOURCE_REPOSITORY"
echo "Source commit: $(git rev-parse HEAD)"
echo "Build script: $BUILD_SCRIPT"
echo "Expected ROM: ${EXPECTED_ROM:-profile-specific output}"
echo "BUILD_TOOLS_DIR: $BUILD_TOOLS_DIR"
"$LUA_BIN" -v
"$LUA_BIN" "$BUILD_SCRIPT" 2>&1 | tee "$OUTPUT_DIR/build.log"

if [[ -n "$EXPECTED_ROM" ]]; then
  test -s "$EXPECTED_ROM" || {
    echo "Build finished but expected ROM '$EXPECTED_ROM' is missing or empty." | tee -a "$OUTPUT_DIR/build.log"
    exit 3
  }
  cp "$EXPECTED_ROM" "$OUTPUT_DIR/$EXPECTED_ROM"
else
  find /workspace/source -type f -iname '*.bin' -size +0c -print0 |
    while IFS= read -r -d '' file; do
      mkdir -p "$OUTPUT_DIR/$(dirname "${file#/workspace/source/}")"
      cp "$file" "$OUTPUT_DIR/${file#/workspace/source/}"
    done
fi

if ! find "$OUTPUT_DIR" -type f -iname '*.bin' -size +0c | grep -q .; then
  echo "Build completed without a non-empty ROM .bin output." | tee -a "$OUTPUT_DIR/build.log"
  exit 3
fi
