FROM ubuntu:24.04 AS builder
RUN apt-get update && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends gcc libc6-dev
WORKDIR /src
COPY src/ ./
RUN gcc -O2 -std=gnu11 -pthread -Wall -Wextra -o tcp_server tcp_server.c -lm \
 && gcc -O2 -std=gnu11 -pthread -Wall -Wextra -o tcp_probe tcp_probe.c -lm \
 && gcc -O2 -std=gnu11 -Wall -Wextra -o burst_sender burst_sender.c -lm

FROM ubuntu:24.04
RUN apt-get update && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
      iproute2 iputils-ping ethtool ca-certificates \
 && rm -rf /var/lib/apt/lists/*
COPY --from=builder /src/tcp_server /usr/local/bin/tcp_server
COPY --from=builder /src/tcp_probe /usr/local/bin/tcp_probe
COPY --from=builder /src/burst_sender /usr/local/bin/burst_sender
COPY bottleneck.sh /usr/local/bin/bottleneck.sh
RUN chmod +x /usr/local/bin/bottleneck.sh

