FROM ubuntu:24.04

ENV DEBIAN_FRONTEND=noninteractive
RUN apt-get update && apt-get install -y --no-install-recommends \
    git lua5.3 lua5.4 lua-filesystem lua-socket make gcc g++ python3 ca-certificates \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /workspace
COPY entrypoint.sh /usr/local/bin/sonlvl-cloud-build
RUN chmod +x /usr/local/bin/sonlvl-cloud-build

ENTRYPOINT ["/usr/local/bin/sonlvl-cloud-build"]
