#include "ns3/applications-module.h"
#include "ns3/core-module.h"
#include "ns3/internet-module.h"
#include "ns3/network-module.h"
#include "ns3/point-to-point-module.h"
#include "ns3/traffic-control-module.h"

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <fstream>
#include <iomanip>
#include <numeric>
#include <random>
#include <sstream>
#include <string>
#include <unordered_set>
#include <vector>

using namespace ns3;

namespace
{

struct SampleRow
{
    int64_t timestampNs;
    uint32_t index;
    uint32_t treatment;
    uint32_t burst;
    uint32_t observedBurst;
    std::string analysisLabel;
    double overlap;
    uint32_t cwnd;
    double rttMs;
    double rttvarMs;
    uint64_t retransmissions;
    uint64_t deliveredBytes;
    double throughputMbps;
    double rtoUs;
    uint32_t bytesInFlight;
    uint32_t congestionState;
    uint32_t queuePackets;
    uint32_t deviceQueuePackets;
    uint64_t queueDrops;
    uint64_t queueTcpDrops;
    uint64_t queueUdpDrops;
    uint64_t queueOtherDrops;
    uint64_t deviceTcpDrops;
    uint64_t deviceUdpDrops;
    uint64_t deviceOtherDrops;
    uint64_t lossStateEntries;
    uint64_t udpSentPackets;
    uint64_t udpSentBytes;
    uint64_t udpReceivedPackets;
    uint64_t udpReceivedBytes;
};

std::vector<SampleRow> g_rows;
Ptr<PacketSink> g_tcpSink;
Ptr<PacketSink> g_udpSink;
Ptr<QueueDisc> g_bottleneckQueueDisc;
Ptr<Queue<Packet>> g_bottleneckDeviceQueue;
uint64_t g_lastTcpBytes = 0;
uint64_t g_lastUdpBytes = 0;
uint64_t g_lastUdpPackets = 0;
uint64_t g_lastQueueDrops = 0;
uint64_t g_queueTcpDrops = 0;
uint64_t g_queueUdpDrops = 0;
uint64_t g_queueOtherDrops = 0;
uint64_t g_deviceTcpDrops = 0;
uint64_t g_deviceUdpDrops = 0;
uint64_t g_deviceOtherDrops = 0;
uint64_t g_lastQueueTcpDrops = 0;
uint64_t g_lastQueueUdpDrops = 0;
uint64_t g_lastQueueOtherDrops = 0;
uint64_t g_lastDeviceTcpDrops = 0;
uint64_t g_lastDeviceUdpDrops = 0;
uint64_t g_lastDeviceOtherDrops = 0;
uint64_t g_lastRetransmissions = 0;
uint64_t g_retransmissions = 0;
uint64_t g_lossStateEntries = 0;
uint64_t g_lastLossStateEntries = 0;
uint64_t g_udpSentPackets = 0;
uint64_t g_udpSentBytes = 0;
uint64_t g_lastUdpSentPackets = 0;
uint64_t g_lastUdpSentBytes = 0;
uint64_t g_udpRxAtMeasurementEnd = 0;
std::unordered_set<uint64_t> g_udpTxUids;
std::unordered_set<uint64_t> g_udpRxUids;
std::unordered_set<uint64_t> g_udpQueueDropUids;
std::unordered_set<uint64_t> g_udpDeviceDropUids;
uint32_t g_cwnd = 0;
uint32_t g_bytesInFlight = 0;
uint32_t g_congestionState = 0;
double g_rttMs = 0.0;
double g_rttvarMs = 0.0;
double g_rtoUs = 0.0;
bool g_haveRtt = false;

std::string g_runId;
std::string g_conditionId;
std::string g_scenarioClass;
std::string g_pattern;
std::string g_tcpVariant;
std::string g_outputCsv;
std::string g_summaryJson;
std::string g_eventLogPath;
std::ofstream g_eventLog;
uint64_t g_directRtoEvents = 0;
double g_measurementStart = 0.0;
double g_measurementEnd = 0.0;
double g_treatmentStart = 0.0;
double g_sampleInterval = 0.05;
double g_period = 0.0;
double g_dutyCycle = 0.0;
double g_phase = 0.0;
double g_tcpStartOffset = 0.1;
double g_attackOnsetOffset = 0.0;
double g_requestedAveragePps = 0.0;
uint32_t g_payloadBytes = 1400;
uint32_t g_attackerCount = 2;

void
CwndTrace(uint32_t, uint32_t value)
{
    g_cwnd = value;
}

void
BytesInFlightTrace(uint32_t, uint32_t value)
{
    g_bytesInFlight = value;
}

void
RttTrace(Time, Time value)
{
    const double sample = value.GetSeconds() * 1000.0;
    if (!g_haveRtt)
    {
        g_rttvarMs = sample / 2.0;
        g_haveRtt = true;
    }
    else
    {
        g_rttvarMs = 0.75 * g_rttvarMs + 0.25 * std::abs(g_rttMs - sample);
    }
    g_rttMs = sample;
}

void
RtoTrace(Time, Time value)
{
    g_rtoUs = static_cast<double>(value.GetMicroSeconds());
    if (g_eventLog)
    {
        g_eventLog << Simulator::Now().GetNanoSeconds() << ",rto_trace_update," << g_rtoUs << ",\n";
    }
}

void
RtoExpiryTrace(Time rto, uint32_t backoffCount)
{
    ++g_directRtoEvents;
    if (g_eventLog)
    {
        g_eventLog << Simulator::Now().GetNanoSeconds() << ",rto_expiry,"
                   << rto.GetMicroSeconds() << ',' << backoffCount << "\n";
    }
}

void
CongestionStateTrace(TcpSocketState::TcpCongState_t,
                     TcpSocketState::TcpCongState_t value)
{
    if (value == TcpSocketState::CA_LOSS)
    {
        ++g_lossStateEntries;
    }
    g_congestionState = static_cast<uint32_t>(value);
    if (g_eventLog)
    {
        g_eventLog << Simulator::Now().GetNanoSeconds() << ",congestion_state," << g_congestionState << ",\n";
    }
}

void
RetransmissionTrace(Ptr<const Packet>,
                    const TcpHeader&,
                    const Address&,
                    const Address&,
                    Ptr<const TcpSocketBase>)
{
    ++g_retransmissions;
}

void
QueueDropTrace(Ptr<const QueueDiscItem> item)
{
    if (auto ipv4 = DynamicCast<const Ipv4QueueDiscItem>(item))
    {
        const uint8_t protocol = ipv4->GetHeader().GetProtocol();
        if (protocol == 6)
        {
            ++g_queueTcpDrops;
        }
        else if (protocol == 17)
        {
            ++g_queueUdpDrops;
            g_udpQueueDropUids.insert(item->GetPacket()->GetUid());
        }
        else
        {
            ++g_queueOtherDrops;
        }
    }
    else
    {
        ++g_queueOtherDrops;
    }
}

void
DeviceQueueDropTrace(Ptr<const Packet> packet)
{
    Ipv4Header header;
    Ptr<Packet> copy = packet->Copy();
    if (copy->PeekHeader(header) == 0)
    {
        ++g_deviceOtherDrops;
        return;
    }
    const uint8_t protocol = header.GetProtocol();
    if (protocol == 6)
    {
        ++g_deviceTcpDrops;
    }
    else if (protocol == 17)
    {
        ++g_deviceUdpDrops;
        g_udpDeviceDropUids.insert(packet->GetUid());
    }
    else
    {
        ++g_deviceOtherDrops;
    }
}

void
UdpTxTrace(Ptr<const Packet> packet)
{
    ++g_udpSentPackets;
    g_udpSentBytes += packet->GetSize();
    g_udpTxUids.insert(packet->GetUid());
}

void
UdpRxTrace(Ptr<const Packet> packet, const Address&)
{
    g_udpRxUids.insert(packet->GetUid());
}

void
AttachTcpTraces()
{
    const std::string path = "/NodeList/0/$ns3::TcpL4Protocol/SocketList/0/";
    Config::ConnectWithoutContext(path + "CongestionWindow", MakeCallback(&CwndTrace));
    Config::ConnectWithoutContext(path + "RTT", MakeCallback(&RttTrace));
    Config::ConnectWithoutContext(path + "RTO", MakeCallback(&RtoTrace));
    Config::ConnectWithoutContext(path + "RtoExpiry", MakeCallback(&RtoExpiryTrace));
    Config::ConnectWithoutContext(path + "BytesInFlight", MakeCallback(&BytesInFlightTrace));
    Config::ConnectWithoutContext(path + "CongState", MakeCallback(&CongestionStateTrace));
    Config::ConnectWithoutContext(path + "Retransmission", MakeCallback(&RetransmissionTrace));
    g_bottleneckQueueDisc->TraceConnectWithoutContext("Drop", MakeCallback(&QueueDropTrace));
    g_bottleneckDeviceQueue->TraceConnectWithoutContext("Drop", MakeCallback(&DeviceQueueDropTrace));
    g_udpSink->TraceConnectWithoutContext("Rx", MakeCallback(&UdpRxTrace));
}

double
PeriodicOverlap(double left, double right)
{
    if (g_period <= 0.0 || g_dutyCycle <= 0.0)
    {
        return 0.0;
    }
    const double first = g_treatmentStart + g_phase;
    const double onDuration = g_period * g_dutyCycle;
    const int64_t firstK = std::max<int64_t>(0, static_cast<int64_t>(std::floor((left - first) / g_period)));
    const int64_t lastK = static_cast<int64_t>(std::floor((right - first) / g_period));
    double overlap = 0.0;
    for (int64_t k = firstK; k <= lastK; ++k)
    {
        const double burstLeft = first + static_cast<double>(k) * g_period;
        const double burstRight = burstLeft + onDuration;
        overlap += std::max(0.0, std::min(right, burstRight) - std::max(left, burstLeft));
    }
    return std::clamp(overlap / (right - left), 0.0, 1.0);
}

void
TakeSample()
{
    const double now = Simulator::Now().GetSeconds();
    const double left = now - g_sampleInterval;
    const uint64_t currentTcpBytes = g_tcpSink->GetTotalRx();
    const uint64_t delivered = currentTcpBytes - g_lastTcpBytes;
    g_lastTcpBytes = currentTcpBytes;
    const uint64_t currentUdpBytes = g_udpSink->GetTotalRx();
    const uint64_t currentUdpPackets = currentUdpBytes / g_payloadBytes;
    const uint64_t udpReceivedBytes = currentUdpBytes - g_lastUdpBytes;
    const uint64_t udpReceivedPackets = currentUdpPackets - g_lastUdpPackets;
    g_lastUdpBytes = currentUdpBytes;
    g_lastUdpPackets = currentUdpPackets;

    const bool attacked = g_pattern != "none";
    const double treatmentOverlap = attacked
        ? std::max(0.0, std::min(now, g_measurementEnd) - std::max(left, g_treatmentStart)) /
              g_sampleInterval
        : 0.0;
    double burstOverlap = 0.0;
    if (g_pattern == "constant")
    {
        burstOverlap = treatmentOverlap;
    }
    else if (g_pattern == "periodic" && treatmentOverlap > 0.0)
    {
        burstOverlap = PeriodicOverlap(left, now);
    }

    SampleRow row{};
    row.timestampNs = Simulator::Now().GetNanoSeconds();
    row.index = static_cast<uint32_t>(g_rows.size());
    row.treatment = treatmentOverlap > 0.0 ? 1 : 0;
    // The transmission-derived flag is the ground truth. The old schedule
    // overlap flag could be shifted at burst boundaries and is retained only
    // as the fractional overlap field for diagnostics.
    row.observedBurst = g_udpSentPackets > g_lastUdpSentPackets ? 1 : 0;
    row.burst = row.observedBurst;
    row.analysisLabel = g_pattern == "none"
        ? "benign"
        : (treatmentOverlap > 0.0
               ? (g_pattern == "periodic"
                      ? "lddos_candidate"
                      : (g_pattern == "aperiodic" ? "aperiodic_control" : "constant_control"))
               : "");
    row.overlap = burstOverlap;
    row.cwnd = g_cwnd;
    row.rttMs = g_rttMs;
    row.rttvarMs = g_rttvarMs;
    row.retransmissions = g_retransmissions - g_lastRetransmissions;
    g_lastRetransmissions = g_retransmissions;
    row.deliveredBytes = delivered;
    row.throughputMbps = static_cast<double>(delivered) * 8.0 / g_sampleInterval / 1e6;
    row.rtoUs = g_rtoUs;
    row.bytesInFlight = g_bytesInFlight;
    row.congestionState = g_congestionState;
    row.queuePackets = g_bottleneckQueueDisc->GetNPackets();
    row.deviceQueuePackets = g_bottleneckDeviceQueue->GetNPackets();
    const uint64_t currentQueueDrops =
        g_bottleneckQueueDisc->GetStats().nTotalDroppedPackets;
    row.queueDrops = currentQueueDrops - g_lastQueueDrops;
    g_lastQueueDrops = currentQueueDrops;
    row.queueTcpDrops = g_queueTcpDrops - g_lastQueueTcpDrops;
    row.queueUdpDrops = g_queueUdpDrops - g_lastQueueUdpDrops;
    row.queueOtherDrops = g_queueOtherDrops - g_lastQueueOtherDrops;
    g_lastQueueTcpDrops = g_queueTcpDrops;
    g_lastQueueUdpDrops = g_queueUdpDrops;
    g_lastQueueOtherDrops = g_queueOtherDrops;
    row.deviceTcpDrops = g_deviceTcpDrops - g_lastDeviceTcpDrops;
    row.deviceUdpDrops = g_deviceUdpDrops - g_lastDeviceUdpDrops;
    row.deviceOtherDrops = g_deviceOtherDrops - g_lastDeviceOtherDrops;
    g_lastDeviceTcpDrops = g_deviceTcpDrops;
    g_lastDeviceUdpDrops = g_deviceUdpDrops;
    g_lastDeviceOtherDrops = g_deviceOtherDrops;
    row.lossStateEntries = g_lossStateEntries - g_lastLossStateEntries;
    g_lastLossStateEntries = g_lossStateEntries;
    row.udpSentPackets = g_udpSentPackets - g_lastUdpSentPackets;
    row.udpSentBytes = g_udpSentBytes - g_lastUdpSentBytes;
    row.udpReceivedPackets = udpReceivedPackets;
    row.udpReceivedBytes = udpReceivedBytes;
    g_lastUdpSentPackets = g_udpSentPackets;
    g_lastUdpSentBytes = g_udpSentBytes;
    g_rows.push_back(row);

    if (now + g_sampleInterval <= g_measurementEnd + 1e-9)
    {
        Simulator::Schedule(Seconds(g_sampleInterval), &TakeSample);
    }
}

void
WriteOutputs(uint32_t seed, double achievedPps)
{
    uint64_t measurementRetransmissions = 0;
    uint64_t measurementQueueDrops = 0;
    uint64_t measurementTcpQueueDrops = 0;
    uint64_t measurementUdpQueueDrops = 0;
    uint64_t measurementOtherQueueDrops = 0;
    uint64_t measurementDeviceTcpDrops = 0;
    uint64_t measurementDeviceUdpDrops = 0;
    uint64_t measurementDeviceOtherDrops = 0;
    uint64_t measurementLossStateEntries = 0;
    for (const auto& row : g_rows)
    {
        measurementRetransmissions += row.retransmissions;
        measurementQueueDrops += row.queueDrops;
        measurementTcpQueueDrops += row.queueTcpDrops;
        measurementUdpQueueDrops += row.queueUdpDrops;
        measurementOtherQueueDrops += row.queueOtherDrops;
        measurementDeviceTcpDrops += row.deviceTcpDrops;
        measurementDeviceUdpDrops += row.deviceUdpDrops;
        measurementDeviceOtherDrops += row.deviceOtherDrops;
        measurementLossStateEntries += row.lossStateEntries;
    }
    uint64_t measurementUdpSentPackets = 0;
    uint64_t measurementUdpReceivedPackets = 0;
    for (const auto& row : g_rows)
    {
        measurementUdpSentPackets += row.udpSentPackets;
        measurementUdpReceivedPackets += row.udpReceivedPackets;
    }
    const uint64_t totalUdpReceivedPackets = g_udpSink->GetTotalRx() / g_payloadBytes;
    const uint64_t measurementEndUdpReceivedPackets = g_udpRxAtMeasurementEnd / g_payloadBytes;
    const uint64_t postMeasurementReceivedPackets =
        totalUdpReceivedPackets >= measurementUdpReceivedPackets
            ? totalUdpReceivedPackets - measurementUdpReceivedPackets
            : 0;
    const uint64_t drainReceivedPackets =
        totalUdpReceivedPackets >= measurementEndUdpReceivedPackets
            ? totalUdpReceivedPackets - measurementEndUdpReceivedPackets
            : 0;

    std::unordered_set<uint64_t> udpAccountedUids = g_udpRxUids;
    udpAccountedUids.insert(g_udpQueueDropUids.begin(), g_udpQueueDropUids.end());
    udpAccountedUids.insert(g_udpDeviceDropUids.begin(), g_udpDeviceDropUids.end());
    uint64_t udpUidResidual = 0;
    if (g_udpTxUids.size() > udpAccountedUids.size())
    {
        udpUidResidual = g_udpTxUids.size() - udpAccountedUids.size();
    }
    else if (udpAccountedUids.size() > g_udpTxUids.size())
    {
        udpUidResidual = udpAccountedUids.size() - g_udpTxUids.size();
    }

    std::ofstream csv(g_outputCsv);
    NS_ABORT_MSG_IF(!csv, "Cannot open output CSV: " << g_outputCsv);
    csv << "timestamp_ns,monotonic_ns,sample_elapsed_s,run_id,scenario_class,condition_id,"
           "sample_index,segment_id,attack_treatment_active,attack_burst_active,"
           "attack_burst_observed,attack_overlap_fraction,cwnd_bytes,rtt_ms,rttvar_ms,retransmits_delta,"
           "acked_bytes_delta,throughput_mbps,attack_requested_pps,attack_achieved_pps,"
           "attack_period_s,attack_duty_cycle,active_attackers,traffic_pattern,"
           "attack_phase_s,pre_attack_baseline_s,tcp_rto_us,tcp_bytes_in_flight,"
           "tcp_congestion_state,queue_packets,queue_drops_delta,queue_tcp_drops_delta,"
           "queue_udp_drops_delta,queue_other_drops_delta,device_queue_packets,"
           "device_tcp_drops_delta,device_udp_drops_delta,device_other_drops_delta,"
           "tcp_loss_state_entries_delta,udp_sent_packets_delta,udp_sent_bytes_delta,"
           "udp_received_packets_delta,udp_received_bytes_delta,analysis_label,data_source,"
           "throughput_source,tcp_variant,seed\n";
    csv << std::fixed << std::setprecision(9);
    for (const auto& row : g_rows)
    {
        csv << row.timestampNs << ',' << row.timestampNs << ',' << g_sampleInterval << ','
            << g_runId << ',' << g_scenarioClass << ',' << g_conditionId << ',' << row.index
            << ",0," << row.treatment << ',' << row.burst << ',' << row.observedBurst << ',' << row.overlap << ','
            << row.cwnd << ',' << row.rttMs << ',' << row.rttvarMs << ','
            << row.retransmissions << ','
            << row.deliveredBytes << ',' << row.throughputMbps << ','
            << g_requestedAveragePps << ',' << achievedPps << ',' << g_period << ','
            << g_dutyCycle << ',' << (g_pattern == "none" ? 0 : g_attackerCount) << ','
            << g_pattern << ',' << g_phase << ',' << (g_treatmentStart - g_measurementStart)
            << ',' << row.rtoUs << ',' << row.bytesInFlight << ',' << row.congestionState
            << ',' << row.queuePackets << ',' << row.queueDrops
            << ',' << row.queueTcpDrops << ',' << row.queueUdpDrops << ',' << row.queueOtherDrops
            << ',' << row.deviceQueuePackets << ',' << row.deviceTcpDrops << ','
            << row.deviceUdpDrops << ',' << row.deviceOtherDrops << ',' << row.lossStateEntries
            << ',' << row.udpSentPackets << ',' << row.udpSentBytes << ','
            << row.udpReceivedPackets << ',' << row.udpReceivedBytes << ',' << row.analysisLabel
            << ",ns3,receiver_application_goodput," << g_tcpVariant << ',' << seed << '\n';
    }

    std::ofstream summary(g_summaryJson);
    NS_ABORT_MSG_IF(!summary, "Cannot open summary JSON: " << g_summaryJson);
    summary << std::fixed << std::setprecision(9)
            << "{\n"
            << "  \"run_id\": \"" << g_runId << "\",\n"
            << "  \"condition_id\": \"" << g_conditionId << "\",\n"
            << "  \"tcp_variant\": \"" << g_tcpVariant << "\",\n"
            << "  \"seed\": " << seed << ",\n"
            << "  \"rows\": " << g_rows.size() << ",\n"
            << "  \"attack_requested_average_pps\": " << g_requestedAveragePps << ",\n"
            << "  \"attack_receiver_achieved_pps\": " << achievedPps << ",\n"
            << "  \"attack_achieved_pps_semantics\": \"receiver packets through measurement end divided by treatment duration; excludes drain tail\",\n"
            << "  \"udp_drain_seconds\": 1.0,\n"
            << "  \"udp_drain_received_packets\": " << drainReceivedPackets << ",\n"
            << "  \"udp_postmeasurement_received_packets\": " << postMeasurementReceivedPackets << ",\n"
            << "  \"udp_row_sent_packets\": " << measurementUdpSentPackets << ",\n"
            << "  \"udp_row_received_packets\": " << measurementUdpReceivedPackets << ",\n"
            << "  \"queue_drops\": " << measurementQueueDrops << ",\n"
            << "  \"queue_tcp_drops\": " << measurementTcpQueueDrops << ",\n"
            << "  \"queue_udp_drops\": " << measurementUdpQueueDrops << ",\n"
            << "  \"queue_other_drops\": " << measurementOtherQueueDrops << ",\n"
            << "  \"device_tcp_drops\": " << measurementDeviceTcpDrops << ",\n"
            << "  \"device_udp_drops\": " << measurementDeviceUdpDrops << ",\n"
            << "  \"device_other_drops\": " << measurementDeviceOtherDrops << ",\n"
            << "  \"udp_uid_sent_packets\": " << g_udpTxUids.size() << ",\n"
            << "  \"udp_uid_received_packets\": " << g_udpRxUids.size() << ",\n"
            << "  \"udp_uid_queue_dropped_packets\": " << g_udpQueueDropUids.size() << ",\n"
            << "  \"udp_uid_device_dropped_packets\": " << g_udpDeviceDropUids.size() << ",\n"
            << "  \"udp_uid_accounted_packets\": " << udpAccountedUids.size() << ",\n"
            << "  \"udp_uid_residual_packets\": " << udpUidResidual << ",\n"
            << "  \"timebase\": \"simulation_relative_ns\",\n"
            << "  \"rttvar_semantics\": \"EWMA absolute RTT deviation derived from RTT trace\",\n"
            << "  \"retransmissions\": " << measurementRetransmissions << ",\n"
            << "  \"tcp_loss_state_entries\": " << measurementLossStateEntries << ",\n"
            << "  \"direct_rto_expiry_events\": " << g_directRtoEvents << ",\n"
            << "  \"loss_state_semantics\": \"CA_LOSS entries; ns-3 documents CA_LOSS as RTO-timeout or SACK-reneging state, not a direct RTO-expiration callback\",\n"
            << "  \"retransmits_semantics\": \"sender TCP retransmission trace events\"\n"
            << "}\n";
}

} // namespace

int
main(int argc, char* argv[])
{
    uint32_t seed = 1;
    double peakPps = 10000.0;
    double constantPps = 1000.0;
    double bottleneckMbps = 100.0;
    double bottleneckDelayMs = 20.0;
    double accessMbps = 1000.0;
    double accessDelayMs = 1.0;
    uint32_t queuePackets = 300;
    double warmup = 30.0;
    double measurement = 120.0;
    double preAttack = 20.0;
    double minRto = 0.5;
    uint32_t tcpBufferBytes = 4 * 1024 * 1024;
    uint32_t tcpMssBytes = 1448;
    bool positiveControl = false;
    double outageDuration = 2.0;

    CommandLine command(__FILE__);
    command.AddValue("runId", "Unique run identity", g_runId);
    command.AddValue("seed", "Independent RNG seed", seed);
    command.AddValue("tcpVariant", "TcpNewReno or TcpCubic", g_tcpVariant);
    command.AddValue("conditionId", "Experimental condition identity", g_conditionId);
    command.AddValue("scenarioClass", "Non-mechanistic class label", g_scenarioClass);
    command.AddValue("pattern", "none, constant, periodic, or aperiodic", g_pattern);
    command.AddValue("period", "Attack period in seconds", g_period);
    command.AddValue("dutyCycle", "Attack duty cycle", g_dutyCycle);
    command.AddValue("phase", "Deterministic phase offset in seconds", g_phase);
    command.AddValue("peakPps", "Periodic per-attacker peak rate", peakPps);
    command.AddValue("constantPps", "Constant-control per-attacker rate", constantPps);
    command.AddValue("attackerCount", "Number of attackers", g_attackerCount);
    command.AddValue("payloadBytes", "UDP and TCP application payload size", g_payloadBytes);
    command.AddValue("bottleneckMbps", "Bottleneck data rate", bottleneckMbps);
    command.AddValue("bottleneckDelayMs", "One-way bottleneck propagation delay", bottleneckDelayMs);
    command.AddValue("accessMbps", "Access-link data rate", accessMbps);
    command.AddValue("accessDelayMs", "One-way access propagation delay", accessDelayMs);
    command.AddValue("queuePackets", "Bottleneck DropTail queue capacity", queuePackets);
    command.AddValue("warmup", "Warm-up duration", warmup);
    command.AddValue("measurement", "Measurement duration", measurement);
    command.AddValue("preAttack", "In-window pre-treatment baseline", preAttack);
    command.AddValue("sampleInterval", "Canonical sampling interval", g_sampleInterval);
    command.AddValue("minRto", "Configured TCP minimum RTO", minRto);
    command.AddValue("tcpBufferBytes", "TCP sender and receiver socket buffer size", tcpBufferBytes);
    command.AddValue("tcpMssBytes", "TCP maximum segment size", tcpMssBytes);
    command.AddValue("tcpStartOffset", "TCP source start time", g_tcpStartOffset);
    command.AddValue("attackOnsetOffset", "Attack onset offset from treatment time", g_attackOnsetOffset);
    command.AddValue("positiveControl", "Run a forced continuous outage positive control", positiveControl);
    command.AddValue("outageDuration", "Positive-control outage duration", outageDuration);
    command.AddValue("outputCsv", "Canonical CSV output path", g_outputCsv);
    command.AddValue("summaryJson", "Run provenance summary path", g_summaryJson);
    command.AddValue("eventLog", "Raw TCP RTO/state trace event log path", g_eventLogPath);
    command.Parse(argc, argv);
    if (positiveControl)
    {
        g_pattern = "constant";
        g_period = 0.0;
        g_dutyCycle = 1.0;
        constantPps = 10000.0;
    }
    Config::SetDefault("ns3::TcpSocket::SegmentSize", UintegerValue(tcpMssBytes));

    NS_ABORT_MSG_IF(g_runId.empty() || g_outputCsv.empty() || g_summaryJson.empty(),
                    "runId, outputCsv, and summaryJson are required");
    if (!g_eventLogPath.empty())
    {
        g_eventLog.open(g_eventLogPath);
        NS_ABORT_MSG_IF(!g_eventLog, "Cannot open event log: " << g_eventLogPath);
        g_eventLog << "timestamp_ns,event_type,value,backoff_count\n";
    }
    NS_ABORT_MSG_IF(g_pattern != "none" && g_pattern != "constant" && g_pattern != "periodic" &&
                        g_pattern != "aperiodic",
                    "Unknown traffic pattern");

    RngSeedManager::SetSeed(seed);
    RngSeedManager::SetRun(1);
    Config::SetDefault("ns3::TcpL4Protocol::SocketType",
                       TypeIdValue(TypeId::LookupByName("ns3::" + g_tcpVariant)));
    Config::SetDefault("ns3::TcpSocketBase::MinRto", TimeValue(Seconds(minRto)));
    Config::SetDefault("ns3::TcpSocket::SndBufSize", UintegerValue(tcpBufferBytes));
    Config::SetDefault("ns3::TcpSocket::RcvBufSize", UintegerValue(tcpBufferBytes));
    g_rtoUs = minRto * 1e6;

    NodeContainer sender;
    sender.Create(1); // Node 0: trace paths below intentionally depend on this.
    NodeContainer routers;
    routers.Create(2);
    NodeContainer receiver;
    receiver.Create(1);
    NodeContainer attackers;
    attackers.Create(g_attackerCount);
    NodeContainer all;
    all.Add(sender);
    all.Add(routers);
    all.Add(receiver);
    all.Add(attackers);
    InternetStackHelper internet;
    internet.Install(all);

    PointToPointHelper access;
    access.SetDeviceAttribute("DataRate", StringValue(std::to_string(accessMbps) + "Mbps"));
    access.SetChannelAttribute("Delay", StringValue(std::to_string(accessDelayMs) + "ms"));
    PointToPointHelper bottleneck;
    bottleneck.SetDeviceAttribute("DataRate", StringValue(std::to_string(bottleneckMbps) + "Mbps"));
    bottleneck.SetChannelAttribute("Delay", StringValue(std::to_string(bottleneckDelayMs) + "ms"));
    // The explicit queue disc below is the scientific bottleneck queue. Keep
    // the device queue generously sized so drops occur at one measurable layer.
    bottleneck.SetQueue("ns3::DropTailQueue<Packet>", "MaxSize", StringValue("1p"));

    NetDeviceContainer senderDevices = access.Install(sender.Get(0), routers.Get(0));
    NetDeviceContainer bottleneckDevices = bottleneck.Install(routers.Get(0), routers.Get(1));
    TrafficControlHelper trafficControl;
    trafficControl.SetRootQueueDisc("ns3::FifoQueueDisc",
                                    "MaxSize",
                                    QueueSizeValue(QueueSize(std::to_string(queuePackets) + "p")));
    QueueDiscContainer bottleneckQueueDiscs = trafficControl.Install(bottleneckDevices.Get(0));
    g_bottleneckQueueDisc = bottleneckQueueDiscs.Get(0);
    g_bottleneckDeviceQueue = bottleneckDevices.Get(0)->GetObject<PointToPointNetDevice>()->GetQueue();
    NetDeviceContainer receiverDevices = access.Install(routers.Get(1), receiver.Get(0));
    std::vector<NetDeviceContainer> attackerDevices;
    for (uint32_t index = 0; index < g_attackerCount; ++index)
    {
        attackerDevices.push_back(access.Install(attackers.Get(index), routers.Get(0)));
    }

    Ipv4AddressHelper address;
    address.SetBase("10.1.0.0", "255.255.255.252");
    address.Assign(senderDevices);
    address.SetBase("10.2.0.0", "255.255.255.252");
    address.Assign(bottleneckDevices);
    address.SetBase("10.3.0.0", "255.255.255.252");
    Ipv4InterfaceContainer receiverInterfaces = address.Assign(receiverDevices);
    for (uint32_t index = 0; index < g_attackerCount; ++index)
    {
        std::ostringstream subnet;
        subnet << "10." << (10 + index) << ".0.0";
        address.SetBase(Ipv4Address(subnet.str().c_str()), "255.255.255.252");
        address.Assign(attackerDevices[index]);
    }
    Ipv4GlobalRoutingHelper::PopulateRoutingTables();

    const uint16_t tcpPort = 5000;
    const uint16_t udpPort = 9000;
    PacketSinkHelper tcpSinkHelper("ns3::TcpSocketFactory",
                                   InetSocketAddress(Ipv4Address::GetAny(), tcpPort));
    ApplicationContainer tcpSinkApps = tcpSinkHelper.Install(receiver.Get(0));
    g_tcpSink = DynamicCast<PacketSink>(tcpSinkApps.Get(0));
    g_measurementStart = warmup;
    g_treatmentStart = g_measurementStart + preAttack + g_attackOnsetOffset;
    // measurement is the treatment duration; the end therefore moves with
    // randomized onset so every run contains exactly 120 s of treatment.
    g_measurementEnd = g_treatmentStart + measurement;
    tcpSinkApps.Start(Seconds(0.0));
    tcpSinkApps.Stop(Seconds(g_measurementEnd + 1.0));

    BulkSendHelper tcpSource("ns3::TcpSocketFactory",
                             InetSocketAddress(receiverInterfaces.GetAddress(1), tcpPort));
    tcpSource.SetAttribute("MaxBytes", UintegerValue(0));
    tcpSource.SetAttribute("SendSize", UintegerValue(g_payloadBytes));
    ApplicationContainer sourceApps = tcpSource.Install(sender.Get(0));
    sourceApps.Start(Seconds(g_tcpStartOffset));
    sourceApps.Stop(Seconds(g_measurementEnd));
    // BulkSend creates its socket at 0.1 s. Attach before the first end-to-end ACK
    // (the configured path RTT is about 44 ms), otherwise initial cwnd/RTO changes
    // are missed and the exported values remain stale.
    Simulator::Schedule(Seconds(g_tcpStartOffset + 0.001), &AttachTcpTraces);

    PacketSinkHelper udpSinkHelper("ns3::UdpSocketFactory",
                                   InetSocketAddress(Ipv4Address::GetAny(), udpPort));
    ApplicationContainer udpSinkApps = udpSinkHelper.Install(receiver.Get(0));
    g_udpSink = DynamicCast<PacketSink>(udpSinkApps.Get(0));
    udpSinkApps.Start(Seconds(0.0));
    udpSinkApps.Stop(Seconds(g_measurementEnd + 1.0));
    g_requestedAveragePps = g_pattern == "none"
        ? 0.0
        : g_attackerCount * (g_pattern == "constant" ? constantPps : peakPps * g_dutyCycle);
    if (g_pattern != "none")
    {
        const double on = g_period * g_dutyCycle;
        const double attackStop = positiveControl
            ? std::min(g_measurementEnd, g_treatmentStart + outageDuration)
            : g_measurementEnd;
        std::vector<std::pair<double, double>> aperiodicBursts;
        if (g_pattern == "aperiodic")
        {
            // One shared random-gap schedule is used by both attackers so the
            // aggregate attack remains synchronized while its start-to-start
            // intervals vary independently around the target period.
            std::mt19937_64 gapRng(static_cast<uint64_t>(seed) * 10ULL + 3ULL);
            std::uniform_real_distribution<double> firstGap(0.0, g_period);
            std::uniform_real_distribution<double> gap(0.5 * g_period, 1.5 * g_period);
            double start = g_treatmentStart + firstGap(gapRng);
            while (start < attackStop)
            {
                aperiodicBursts.emplace_back(start, std::min(start + on, attackStop));
                start += gap(gapRng);
            }
        }
        for (uint32_t index = 0; index < g_attackerCount; ++index)
        {
            const double pps = g_pattern == "constant" ? constantPps : peakPps;
            OnOffHelper attack("ns3::UdpSocketFactory",
                               InetSocketAddress(receiverInterfaces.GetAddress(1), udpPort));
            attack.SetAttribute("PacketSize", UintegerValue(g_payloadBytes));
            attack.SetAttribute("DataRate", DataRateValue(DataRate(
                static_cast<uint64_t>(pps * g_payloadBytes * 8.0))));
            if (g_pattern == "constant")
            {
                attack.SetAttribute("OnTime", StringValue("ns3::ConstantRandomVariable[Constant=10000]"));
                attack.SetAttribute("OffTime", StringValue("ns3::ConstantRandomVariable[Constant=0]"));
            }
            else if (g_pattern == "periodic")
            {
                const double off = g_period - on;
                attack.SetAttribute("OnTime", StringValue(
                    "ns3::ConstantRandomVariable[Constant=" + std::to_string(on) + "]"));
                attack.SetAttribute("OffTime", StringValue(
                    "ns3::ConstantRandomVariable[Constant=" + std::to_string(off) + "]"));
            }
            if (g_pattern == "aperiodic")
            {
                for (const auto& burst : aperiodicBursts)
                {
                    OnOffHelper burstAttack("ns3::UdpSocketFactory",
                                             InetSocketAddress(receiverInterfaces.GetAddress(1), udpPort));
                    burstAttack.SetAttribute("PacketSize", UintegerValue(g_payloadBytes));
                    burstAttack.SetAttribute("DataRate", DataRateValue(DataRate(
                        static_cast<uint64_t>(pps * g_payloadBytes * 8.0))));
                    burstAttack.SetAttribute("OnTime", StringValue("ns3::ConstantRandomVariable[Constant=" +
                                                                         std::to_string(burst.second - burst.first) + "]"));
                    burstAttack.SetAttribute("OffTime", StringValue("ns3::ConstantRandomVariable[Constant=0]"));
                    ApplicationContainer apps = burstAttack.Install(attackers.Get(index));
                    DynamicCast<OnOffApplication>(apps.Get(0))->TraceConnectWithoutContext(
                        "Tx", MakeCallback(&UdpTxTrace));
                    apps.Start(Seconds(burst.first));
                    apps.Stop(Seconds(burst.second));
                }
            }
            else
            {
                ApplicationContainer apps = attack.Install(attackers.Get(index));
                DynamicCast<OnOffApplication>(apps.Get(0))->TraceConnectWithoutContext(
                    "Tx", MakeCallback(&UdpTxTrace));
                apps.Start(Seconds(g_treatmentStart + (g_pattern == "periodic" ? g_phase : 0.0)));
                apps.Stop(Seconds(attackStop));
            }
        }
    }

    Simulator::Schedule(Seconds(g_measurementStart), []() {
        g_lastTcpBytes = g_tcpSink->GetTotalRx();
        g_lastUdpBytes = g_udpSink->GetTotalRx();
        g_lastUdpPackets = g_udpSink->GetTotalRx() / g_payloadBytes;
        g_lastQueueDrops = g_bottleneckQueueDisc->GetStats().nTotalDroppedPackets;
        g_lastQueueTcpDrops = g_queueTcpDrops;
        g_lastQueueUdpDrops = g_queueUdpDrops;
        g_lastQueueOtherDrops = g_queueOtherDrops;
        g_lastDeviceTcpDrops = g_deviceTcpDrops;
        g_lastDeviceUdpDrops = g_deviceUdpDrops;
        g_lastDeviceOtherDrops = g_deviceOtherDrops;
        g_lastRetransmissions = g_retransmissions;
        g_lastLossStateEntries = g_lossStateEntries;
        g_lastUdpSentPackets = g_udpSentPackets;
        g_lastUdpSentBytes = g_udpSentBytes;
    });
    Simulator::Schedule(Seconds(g_measurementStart + g_sampleInterval), &TakeSample);
    Simulator::Schedule(Seconds(g_measurementEnd), []() {
        g_udpRxAtMeasurementEnd = g_udpSink->GetTotalRx();
    });
    constexpr double drainSeconds = 1.0;
    Simulator::Stop(Seconds(g_measurementEnd + drainSeconds));
    Simulator::Run();

    const double treatmentDuration = std::max(1e-9, g_measurementEnd - g_treatmentStart);
    const double achievedPps = g_pattern == "none"
        ? 0.0
        : static_cast<double>(g_udpRxAtMeasurementEnd) / g_payloadBytes / treatmentDuration;
    WriteOutputs(seed, achievedPps);
    Simulator::Destroy();
    return 0;
}
