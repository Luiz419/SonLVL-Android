# SonLVL Cloud ROM Build — Cloud Run Jobs

This container is a run-to-completion build worker intended for Google Cloud Run Jobs.

## Required environment variables

- `SOURCE_REPOSITORY`: HTTPS GitHub repository containing the disassembly/decompilation.
- `SOURCE_REF`: branch, tag, or commit (default `main`).
- `PROFILE`: `Sonic1`, `Sonic2`, `Sonic3`, or `Sonic3K`.
- `BUILD_SCRIPT`: Lua build script path (default `build.lua`).
- `OUTPUT_DIR`: output directory (default `/workspace/output`).

## Build and test locally

```sh
docker build -t sonlvl-cloud-rom ./cloudrun
docker run --rm \
  -e SOURCE_REPOSITORY=https://github.com/OWNER/DECOMP.git \
  -e SOURCE_REF=main -e PROFILE=Sonic1 \
  -v "$PWD/output:/workspace/output" \
  sonlvl-cloud-rom
```

## Cloud Run Jobs deployment notes

Deploy this image as a Cloud Run Job, configure the environment variables above,
and use the Cloud Run Jobs API to execute it. The output directory is ephemeral
inside the task; for a production app integration, upload the ROM and logs to
a private Cloud Storage bucket and return a short-lived signed download URL.
Do not place Google credentials or GitHub tokens in the Android APK.

## Compatibility note

The worker provides common Linux/Lua build dependencies only. Each decompilation
may require project-specific native assemblers, data-generation tools, flags,
or additional libraries. This generic runner does not yet certify the build
scripts for every Sonic 1/2/3K source tree; validate the chosen source and
install its exact toolchain before exposing this as a production button in the app.
