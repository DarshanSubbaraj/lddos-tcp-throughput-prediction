from pathlib import Path

ROOT = Path('/home/darshan/src/ns-3.46.1/src/internet/model')
HEADER = ROOT / 'tcp-socket-base.h'
SOURCE = ROOT / 'tcp-socket-base.cc'

def replace_once(path: Path, old: str, new: str) -> None:
    text = path.read_text()
    count = text.count(old)
    if count != 1:
        raise SystemExit(f'{path}: expected one match, found {count}')
    path.write_text(text.replace(old, new, 1))

if not HEADER.with_name('tcp-socket-base.h.pre-rto').exists():
    raise SystemExit('Missing backup tcp-socket-base.h.pre-rto')
if not SOURCE.with_name('tcp-socket-base.cc.pre-rto').exists():
    raise SystemExit('Missing backup tcp-socket-base.cc.pre-rto')

replace_once(
    HEADER,
    '    TracedCallback<TcpSocketState::TcpCongState_t, TcpSocketState::TcpCongState_t> '
    'm_congStateTrace;\n',
    '    TracedCallback<TcpSocketState::TcpCongState_t, TcpSocketState::TcpCongState_t> '
    'm_congStateTrace;\n\n'
    '    /** Trace callback for a genuine retransmission timer expiry. */\n'
    '    TracedCallback<Time, uint32_t> m_rtoExpiryTrace;\n',
)
replace_once(
    HEADER,
    '    EventId m_retxEvent{};     //!< Retransmission event\n',
    '    EventId m_retxEvent{};     //!< Retransmission event\n'
    '    uint32_t m_rtoBackoffCount{0}; //!< Consecutive retransmission timer expiries\n',
)
replace_once(
    SOURCE,
    '            .AddTraceSource("RTO",\n'
    '                            "Retransmission timeout",\n'
    '                            MakeTraceSourceAccessor(&TcpSocketBase::m_rto),\n'
    '                            "ns3::TracedValueCallback::Time")\n',
    '            .AddTraceSource("RTO",\n'
    '                            "Retransmission timeout",\n'
    '                            MakeTraceSourceAccessor(&TcpSocketBase::m_rto),\n'
    '                            "ns3::TracedValueCallback::Time")\n'
    '            .AddTraceSource("RtoExpiry",\n'
    '                            "Genuine retransmission timer expiry",\n'
    '                            MakeTraceSourceAccessor(&TcpSocketBase::m_rtoExpiryTrace),\n'
    '                            "ns3::TracedCallback::TimeUint32")\n',
)
replace_once(
    SOURCE,
    '    // Reset the data retransmission count. We got a new ACK!\n'
    '    m_dataRetrCount = m_dataRetries;\n',
    '    // Reset the data retransmission count. We got a new ACK!\n'
    '    m_dataRetrCount = m_dataRetries;\n'
    '    m_rtoBackoffCount = 0;\n',
)
replace_once(
    SOURCE,
    '    if (m_state == CLOSED || m_state == TIME_WAIT)\n'
    '    {\n'
    '        return;\n'
    '    }\n\n'
    '    if (m_state == SYN_SENT)\n',
    '    if (m_state == CLOSED || m_state == TIME_WAIT)\n'
    '    {\n'
    '        return;\n'
    '    }\n\n'
    '    ++m_rtoBackoffCount;\n'
    '    m_rtoExpiryTrace(m_rto.Get(), m_rtoBackoffCount);\n\n'
    '    if (m_state == SYN_SENT)\n',
)
print('RTO expiry instrumentation applied')

