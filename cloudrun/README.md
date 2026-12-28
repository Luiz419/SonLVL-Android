# SonLVL Cloud ROM Build — Cloud Run Jobs

This worker runs the upstream Lua build scripts in a Linux container and collects
the ROM and diagnostics. It does not embed copyrighted game ROMs or source assets
in the Android APK; the public disassembly is fetched at runtime.

## Profiles

| Profile | Upstream source | Script | Expected ROM |
| --- | --- | --- | --- |
| Sonic2 | `sonicretro/s2disasm` | `build.lua` | `s2built.bin` |
| Sonic3 | `sonicretro/skdisasm` | `buildS3.lua` | `s3built.bin` |
| Sonic3K | `sonicretro/skdisasm` | `buildS3Complete.lua` | `sonic3k.bin` |

Sonic3K means the combined Sonic 3 & Knuckles build. The upstream skdisasm also
has a separate `buildSK.lua` script to generate `skbuilt.bin`; it is not a
separate app profile yet.

## Required environment variables

- `SOURCE_REPOSITORY`: HTTPS GitHub repository containing the disassembly.
- `SOURCE_REF`: branch, tag, or commit (default `main`).
- `PROFILE`: `Sonic1`, `Sonic2`, `Sonic3`, or `Sonic3K`.
- `BUILD_SCRIPT`: optional Lua script override; must be relative to checkout.
- `OUTPUT_DIR`: output directory (default `/workspace/output`).

## Build and test locally

```sh
docker build -t sonlvl-cloud-rom ./cloudrun
docker run --rm \
  -e SOURCE_REPOSITORY=https://github.com/sonicretro/s2disasm \
  -e SOURCE_REF=master -e PROFILE=Sonic2 \
  -v "$PWD/output:/workspace/output" \
  sonlvl-cloud-rom
```

Use `https://github.com/sonicretro/skdisasm` with `Sonic3` or `Sonic3K`
for the respective builds. A successful run must produce the exact non-empty
output named for the selected profile; arbitrary BIN files are not accepted as
proof that the requested ROM was built.

## Cloud Run Jobs deployment notes

Deploy this image as a Cloud Run Job and configure the environment variables.
The task's output directory is ephemeral; production integration should upload
the ROM and logs to a private Cloud Storage bucket and return a short-lived
signed URL. Never place cloud credentials or GitHub tokens in the APK.

## Toolchain notes and limitations

The upstream scripts are responsible for data generation, audio/PCM/DAC
conversion, assembly, compression, and header/checksum finalization. The image
installs Lua, CMake, make, GCC/G++, and standard Linux runtime packages needed
by the upstream tool bundle. Native assembler and p2bin executables are supplied
by the selected upstream checkout, and the S2 script may compile its Saxman
utility from its bundled source.

The worker performs runtime checks and retains build logs, but this repository
has not yet run successful end-to-end clean builds for every profile in CI.
The first build against each upstream revision should be considered a
verification run; report missing tools, architecture/library issues, or source
script failures from the attached log rather than presenting a profile as
certified.
