FROM ubuntu:24.04

ENV DEBIAN_FRONTEND=noninteractive
# Lua 5.3 is required by s2disasm; CMake/compiler are used to build Saxman
# from the source bundled with the disassembly when no prebuilt tool is found.
RUN apt-get update && apt-get install -y --no-install-recommends \
    git lua5.3 lua5.4 lua-filesystem lua-socket make cmake gcc g++ \
    python3 ca-certificates file binutils libc6 libstdc++6 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /workspace
COPY entrypoint.sh /usr/local/bin/sonlvl-cloud-build
RUN chmod +x /usr/local/bin/sonlvl-cloud-build

ENTRYPOINT ["/usr/local/bin/sonlvl-cloud-build"]
