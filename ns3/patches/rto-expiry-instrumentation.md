# ns-3.46.1 direct RTO-expiry instrumentation

The current pilot logs `RTO` attribute updates and `CA_LOSS` state changes,
but neither is a direct retransmission-timer expiry. Do not label either event
as `rto_expiry`.

## Required ns-3 change

In the ns-3.46.1 TCP implementation (`src/internet/model/tcp-socket-base.h/.cc`):

1. Add a `TracedCallback<Time, uint32_t>` trace source named `RtoExpiry` to
   `TcpSocketBase`.
2. Register it in `TcpSocketBase::GetTypeId()` with the description
   `Retransmission timer expiry`.
3. Invoke the trace at the beginning of `TcpSocketBase::ReTxTimeout()`, after
   the closed/time-wait guard has been evaluated and immediately before the
   timeout processing changes TCP state.
4. Include the current simulation timestamp, current RTO in microseconds, and
   the consecutive-expiry backoff count in the emitted event. The backoff count
   must reset only when a cumulative ACK advances the acknowledged sequence.

The pilot must connect to the new trace and write rows with this exact event
type:

```text
timestamp_ns,rto_expiry,rto_us,backoff_count
```

`RTO` trace updates and `CA_LOSS` transitions remain separate evidence fields.

## Acceptance test

After rebuilding ns-3.46.1:

1. Run the existing positive-control scenario that deliberately causes a
   sustained outage.
2. Confirm at least one `rto_expiry` row is present.
3. Confirm the event timestamp is within the outage interval.
4. Confirm `backoff_count` increments for consecutive expiries and resets after
   a cumulative ACK.
5. Run the 18-run G6 pilot again. The batch is acceptable only when the event
   logs are present and the audit reports direct event counts independently of
   `CA_LOSS`.

Until this acceptance test passes, the G6 results are structural/feasibility
evidence only and must not support a direct RTO-mediated claim.
