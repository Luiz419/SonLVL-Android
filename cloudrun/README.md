# SonLVL Cloud ROM Build — Cloud Run Jobs

This worker invokes the upstream Lua ROM-build scripts against a public Sonic Retro disassembly source. It does not bundle copyrighted game ROMs or source assets into the Android APK.

## Profiles

| Profile | Official source | Build script | Expected output |
|---|---|---|---|
| Sonic1 | `sonicretro/s1disasm` | `build.lua` | profile-dependent BIN outputs |
| Sonic2 | `sonicretro/s2disasm` | `build.lua` | `s2built.bin` |
| Sonic3 | `sonicretro/skdisasm` | `buildS3.lua` | `s3built.bin` |
| SonicSK | `sonicretro/skdisasm` | `buildSK.lua` | `skbuilt.bin` |
| Sonic3K | `sonicretro/skdisasm` | `buildS3Complete.lua` | `sonic3k.bin` |

The workflow selects the official repository automatically for each profile. A public GitHub repository override is optional and intended for forks or testing; a script override is also optional. Sonic3K is the combined Sonic 3 & Knuckles build; SonicSK builds standalone Sonic & Knuckles.

## Environment

- `PROFILE`: one of `Sonic1`, `Sonic2`, `Sonic3`, `SonicSK`, `Sonic3K`.
- `SOURCE_REPOSITORY`: optional public GitHub URL; defaults according to profile.
- `SOURCE_REF`: source branch/tag/commit; defaults to `master`.
- `BUILD_SCRIPT`: optional Lua build-script override.
- `OUTPUT_DIR`: destination directory (default `/workspace/output`).

## Local run

```sh
docker build -t sonlvl-cloud-rom ./cloudrun
docker run --rm -e PROFILE=Sonic2 -e SOURCE_REF=master \
  -v "$PWD/output:/workspace/output" sonlvl-cloud-rom
```

The script validates source selection, expected upstream tool presence/architecture/dependencies, then requires the exact non-empty ROM output for S2/S3/S&K/S3K. Diagnostics include the resolved source commit and build log.

## Deployment notes and verification

Cloud Run Jobs have ephemeral storage. A production integration should upload outputs and logs to a private Cloud Storage bucket and return a short-lived signed URL; never place cloud credentials or GitHub tokens in the APK.

The worker provisions Lua 5.3 and native build dependencies. Upstream scripts handle data generation, PCM/DAC/audio, assembly, compression, and ROM header/checksum processing. **This integration is not considered verified until each target's clean end-to-end build succeeds in Actions.** An artifact with an arbitrary BIN or a passing preflight alone is not evidence of successful ROM compilation.
