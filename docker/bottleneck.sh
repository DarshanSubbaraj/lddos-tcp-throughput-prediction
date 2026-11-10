#!/bin/sh
set -eu

: "${RATE:?RATE is required}"
: "${DELAY:?DELAY is required}"
: "${LOSS:?LOSS is required}"
: "${QUEUE_LIMIT_PACKETS:=1000}"
: "${TBF_BURST:=64kb}"
: "${DISABLE_OFFLOAD:=0}"
: "${QDISC_EVIDENCE_PATH:?QDISC_EVIDENCE_PATH is required}"
: "${QDISC_POST_EVIDENCE_PATH:?QDISC_POST_EVIDENCE_PATH is required}"

sysctl -w net.ipv4.ip_forward=1
WAN_IF="$(ip -o route show 172.29.0.0/24 | awk '{print $3}' | head -n 1)"
: "${WAN_IF:?Could not resolve server-side interface}"
if [ "$DISABLE_OFFLOAD" = "1" ]; then
  ethtool -K "$WAN_IF" tso off gso off gro off
  ethtool -k "$WAN_IF" | grep -q '^tcp-segmentation-offload: off$'
  ethtool -k "$WAN_IF" | grep -q '^generic-segmentation-offload: off$'
  ethtool -k "$WAN_IF" | grep -q '^generic-receive-offload: off$'
fi
tc qdisc replace dev "$WAN_IF" root handle 1: tbf rate "$RATE" burst "$TBF_BURST" latency 50ms
tc qdisc replace dev "$WAN_IF" parent 1:1 handle 10: netem delay "$DELAY" loss "$LOSS" limit "$QUEUE_LIMIT_PACKETS"
{
  date -u +%Y-%m-%dT%H:%M:%SZ
  uname -a
  printf 'configured_rate=%s configured_delay=%s configured_loss=%s configured_queue_limit_packets=%s configured_tbf_burst=%s disable_offload=%s\n' \
    "$RATE" "$DELAY" "$LOSS" "$QUEUE_LIMIT_PACKETS" "$TBF_BURST" "$DISABLE_OFFLOAD"
  sysctl net.ipv4.tcp_congestion_control
  sysctl net.ipv4.tcp_available_congestion_control
  ip -br address
  ip route
  ethtool -k "$WAN_IF"
  tc -s qdisc show dev "$WAN_IF"
} | tee "$QDISC_EVIDENCE_PATH"

capture_post() {
  {
    date -u +%Y-%m-%dT%H:%M:%SZ
    uname -a
    sysctl net.ipv4.tcp_congestion_control
    ethtool -k "$WAN_IF"
    tc -s qdisc show dev "$WAN_IF"
  } > "$QDISC_POST_EVIDENCE_PATH"
  exit 0
}

trap capture_post TERM INT
while :; do
  sleep 1 &
  wait $!
done

