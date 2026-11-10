#include <arpa/inet.h>
#include <errno.h>
#include <linux/tcp.h>
#include <math.h>
#include <pthread.h>
#include <stdatomic.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/socket.h>
#include <time.h>
#include <unistd.h>

static atomic_int running = 1;
static int connection_fd = -1;

static const char *required_env(const char *name) {
    const char *value = getenv(name);
    if (!value || !*value) {
        fprintf(stderr, "Missing environment variable %s\n", name);
        exit(2);
    }
    return value;
}

static uint64_t monotonic_ns(void) {
    struct timespec now;
    clock_gettime(CLOCK_MONOTONIC, &now);
    return (uint64_t)now.tv_sec * 1000000000ULL + (uint64_t)now.tv_nsec;
}

static void wait_until_realtime(uint64_t target_ns) {
    struct timespec target = {.tv_sec = (time_t)(target_ns / 1000000000ULL), .tv_nsec = (long)(target_ns % 1000000000ULL)};
    while (clock_nanosleep(CLOCK_REALTIME, TIMER_ABSTIME, &target, NULL) == EINTR) {}
}

static void wait_until_monotonic(uint64_t target_ns) {
    struct timespec target = {.tv_sec = (time_t)(target_ns / 1000000000ULL), .tv_nsec = (long)(target_ns % 1000000000ULL)};
    while (clock_nanosleep(CLOCK_MONOTONIC, TIMER_ABSTIME, &target, NULL) == EINTR) {}
}

static double periodic_overlap_seconds(
    double window_start_s,
    double window_end_s,
    double period_s,
    double on_duration_s
) {
    if (window_end_s <= window_start_s || period_s <= 0 || on_duration_s <= 0) return 0;
    long long burst_index = (long long)floor(window_start_s / period_s);
    if (burst_index < 0) burst_index = 0;
    double overlap_s = 0;
    for (;; burst_index++) {
        double burst_start_s = (double)burst_index * period_s;
        if (burst_start_s >= window_end_s) break;
        double burst_end_s = burst_start_s + on_duration_s;
        double overlap_start_s = fmax(window_start_s, burst_start_s);
        double overlap_end_s = fmin(window_end_s, burst_end_s);
        if (overlap_end_s > overlap_start_s) overlap_s += overlap_end_s - overlap_start_s;
    }
    return overlap_s;
}

static void *send_forever(void *unused) {
    (void)unused;
    size_t size = 65536;
    char *buffer = malloc(size);
    memset(buffer, 0x5a, size);
    while (atomic_load(&running)) {
        ssize_t sent = send(connection_fd, buffer, size, MSG_NOSIGNAL);
        if (sent < 0 && errno != EINTR) break;
    }
    free(buffer);
    return NULL;
}

static int connect_with_retry(const char *server_ip, uint64_t deadline_monotonic_ns) {
    while (monotonic_ns() < deadline_monotonic_ns) {
        int fd = socket(AF_INET, SOCK_STREAM, 0);
        struct sockaddr_in destination = {.sin_family = AF_INET, .sin_port = htons(5201)};
        inet_pton(AF_INET, server_ip, &destination.sin_addr);
        if (connect(fd, (struct sockaddr *)&destination, sizeof(destination)) == 0) return fd;
        close(fd);
        usleep(100000);
    }
    return -1;
}

int main(void) {
    const char *server_ip = required_env("SERVER_IP");
    const char *output_path = required_env("RAW_CSV_PATH");
    const char *run_id = required_env("RUN_ID");
    const char *scenario = required_env("SCENARIO_CLASS");
    const char *condition_id = required_env("CONDITION_ID");
    int active_attackers = atoi(required_env("ACTIVE_ATTACKERS"));
    double requested_pps = atof(required_env("BURST_RATE_PPS"));
    double period_s = atof(required_env("ATTACK_PERIOD_S"));
    double duty = atof(required_env("ATTACK_DUTY_CYCLE"));
    double attack_phase_s = atof(required_env("ATTACK_PHASE_S"));
    double pre_attack_baseline_s = atof(required_env("PRE_ATTACK_BASELINE_S"));
    const char *traffic_pattern = required_env("TRAFFIC_PATTERN");
    uint64_t experiment_start_ns = strtoull(required_env("EXPERIMENT_START_EPOCH_NS"), NULL, 10);
    uint64_t attack_start_epoch_ns =
        strtoull(required_env("ATTACK_START_EPOCH_NS"), NULL, 10);
    uint64_t attack_end_epoch_ns =
        strtoull(required_env("ATTACK_END_EPOCH_NS"), NULL, 10);
    uint64_t treatment_start_epoch_ns =
        strtoull(required_env("TREATMENT_START_EPOCH_NS"), NULL, 10);
    double warmup_s = atof(required_env("WARMUP_S"));
    double measurement_s = atof(required_env("MEASUREMENT_S"));
    double interval_s = atof(required_env("SAMPLE_INTERVAL_S"));
    int payload_bytes = atoi(required_env("ATTACK_PAYLOAD_BYTES"));
    int burst_packets = active_attackers > 0 ? (int)llround(requested_pps * period_s * duty) : 0;
    int samples = (int)llround(measurement_s / interval_s);
    uint64_t interval_ns = (uint64_t)llround(interval_s * 1e9);
    uint64_t warmup_ns = (uint64_t)llround(warmup_s * 1e9);

    wait_until_realtime(experiment_start_ns);
    uint64_t experiment_start_monotonic_ns = monotonic_ns();
    uint64_t attack_start_monotonic_ns =
        experiment_start_monotonic_ns + (attack_start_epoch_ns - experiment_start_ns);
    uint64_t attack_end_monotonic_ns =
        experiment_start_monotonic_ns + (attack_end_epoch_ns - experiment_start_ns);
    uint64_t treatment_start_monotonic_ns =
        experiment_start_monotonic_ns + (treatment_start_epoch_ns - experiment_start_ns);
    connection_fd = connect_with_retry(server_ip, experiment_start_monotonic_ns + 5000000000ULL);
    if (connection_fd < 0) {
        fprintf(stderr, "Could not connect to TCP server\n");
        return 2;
    }
    pthread_t sender;
    pthread_create(&sender, NULL, send_forever, NULL);
    uint64_t measurement_start_monotonic_ns = experiment_start_monotonic_ns + warmup_ns;
    wait_until_monotonic(measurement_start_monotonic_ns);

    struct tcp_info previous = {0};
    socklen_t previous_length = sizeof(previous);
    if (getsockopt(connection_fd, IPPROTO_TCP, TCP_INFO, &previous, &previous_length) != 0) {
        perror("initial TCP_INFO");
        return 2;
    }
    uint64_t previous_monotonic_ns = monotonic_ns();

    FILE *output = fopen(output_path, "w");
    if (!output) {
        perror("CSV fopen");
        return 2;
    }
    fprintf(output,
        "timestamp_ns,monotonic_ns,sample_elapsed_s,run_id,scenario_class,condition_id,sample_index,segment_id,cwnd_bytes,rtt_ms,rttvar_ms,"
        "tcp_rto_us,tcp_ca_state,tcp_retransmits_current,tcp_unacked,tcp_sacked,tcp_lost,tcp_delivery_rate_bps,tcp_total_retrans,tcp_backoff,tcp_state,"
        "retransmits_delta,packets_sent_delta,acked_bytes_delta,throughput_mbps,attack_requested_pps,"
        "attack_achieved_pps,attack_period_s,attack_duty_cycle,attack_burst_packets,"
        "active_attackers,attack_payload_bytes,attack_treatment_active,attack_burst_active,attack_overlap_fraction,traffic_pattern,attack_phase_s,"
        "pre_attack_baseline_s\n");

    uint64_t maximum_lateness_ns = interval_ns / 4;
    int status = 0;
    int segment_id = 0;
    for (int index = 0; index < samples; index++) {
        uint64_t target_monotonic_ns =
            measurement_start_monotonic_ns + (uint64_t)(index + 1) * interval_ns;
        wait_until_monotonic(target_monotonic_ns);
        uint64_t now_monotonic_ns = monotonic_ns();
        if (now_monotonic_ns > target_monotonic_ns + maximum_lateness_ns) {
            fprintf(stderr,
                "Sampling deadline missed at index %d by %.3f ms; skipping the grid point "
                "and starting a new counter segment\n",
                index, (double)(now_monotonic_ns - target_monotonic_ns) / 1e6);
            socklen_t reset_length = sizeof(previous);
            if (getsockopt(connection_fd, IPPROTO_TCP, TCP_INFO, &previous, &reset_length) != 0) {
                perror("TCP_INFO reset");
                status = 2;
                break;
            }
            previous_monotonic_ns = now_monotonic_ns;
            segment_id++;
            continue;
        }
        if (target_monotonic_ns <= previous_monotonic_ns + interval_ns / 2) {
            fprintf(stderr,
                "Skipping grid index %d because it is too close to the counter reset\n", index);
            continue;
        }
        uint64_t stable_timestamp_ns =
            experiment_start_ns + (now_monotonic_ns - experiment_start_monotonic_ns);
        struct tcp_info info = {0};
        socklen_t length = sizeof(info);
        if (getsockopt(connection_fd, IPPROTO_TCP, TCP_INFO, &info, &length) != 0) {
            perror("TCP_INFO");
            return 2;
        }
        uint64_t retrans_delta = info.tcpi_total_retrans >= previous.tcpi_total_retrans
            ? info.tcpi_total_retrans - previous.tcpi_total_retrans : 0;
        uint64_t segments_delta = info.tcpi_data_segs_out >= previous.tcpi_data_segs_out
            ? info.tcpi_data_segs_out - previous.tcpi_data_segs_out : 0;
        uint64_t acked_delta = info.tcpi_bytes_acked >= previous.tcpi_bytes_acked
            ? info.tcpi_bytes_acked - previous.tcpi_bytes_acked : 0;
        double elapsed_s = (double)(now_monotonic_ns - previous_monotonic_ns) / 1e9;
        double throughput_mbps = elapsed_s > 0 ? ((double)acked_delta * 8.0 / elapsed_s / 1e6) : 0;
        uint64_t cwnd_bytes = (uint64_t)info.tcpi_snd_cwnd * (uint64_t)info.tcpi_snd_mss;
        uint64_t treatment_window_start_ns = previous_monotonic_ns > treatment_start_monotonic_ns
            ? previous_monotonic_ns : treatment_start_monotonic_ns;
        uint64_t treatment_window_end_ns = now_monotonic_ns < attack_end_monotonic_ns
            ? now_monotonic_ns : attack_end_monotonic_ns;
        int treatment_active = active_attackers > 0 &&
            treatment_window_end_ns > treatment_window_start_ns;
        int burst_active = 0;
        double attack_overlap_fraction = 0;
        if (treatment_active && strcmp(traffic_pattern, "constant") == 0) {
            double overlap_s =
                (double)(treatment_window_end_ns - treatment_window_start_ns) / 1e9;
            attack_overlap_fraction = overlap_s / elapsed_s;
        } else if (treatment_active && strcmp(traffic_pattern, "periodic") == 0) {
            double window_start_s =
                (double)(treatment_window_start_ns - attack_start_monotonic_ns) / 1e9;
            double window_end_s =
                (double)(treatment_window_end_ns - attack_start_monotonic_ns) / 1e9;
            double on_duration_s = period_s * duty;
            double overlap_s = periodic_overlap_seconds(
                window_start_s, window_end_s, period_s, on_duration_s
            );
            attack_overlap_fraction = overlap_s / elapsed_s;
        }
        if (attack_overlap_fraction < 0) attack_overlap_fraction = 0;
        if (attack_overlap_fraction > 1) attack_overlap_fraction = 1;
        burst_active = attack_overlap_fraction > 0;
        uint64_t delivery_rate_bps = info.tcpi_delivery_rate * 8ULL;
        fprintf(output,
            "%llu,%llu,%.9f,%s,%s,%s,%d,%d,%llu,%.6f,%.6f,"
            "%u,%u,%u,%u,%u,%u,%llu,%u,%u,%u,"
            "%llu,%llu,%llu,%.9f,%.6f,nan,%.9f,%.9f,%d,%d,%d,%d,%d,%.9f,%s,%.9f,%.9f\n",
            (unsigned long long)stable_timestamp_ns, (unsigned long long)now_monotonic_ns,
            elapsed_s, run_id, scenario, condition_id, index, segment_id,
            (unsigned long long)cwnd_bytes, info.tcpi_rtt / 1000.0, info.tcpi_rttvar / 1000.0,
            info.tcpi_rto, info.tcpi_ca_state, info.tcpi_retransmits,
            info.tcpi_unacked, info.tcpi_sacked, info.tcpi_lost,
            (unsigned long long)delivery_rate_bps, info.tcpi_total_retrans,
            info.tcpi_backoff, info.tcpi_state,
            (unsigned long long)retrans_delta, (unsigned long long)segments_delta,
            (unsigned long long)acked_delta,
            throughput_mbps, requested_pps, period_s, duty, burst_packets,
            active_attackers, payload_bytes, treatment_active, burst_active, attack_overlap_fraction,
            traffic_pattern, attack_phase_s,
            pre_attack_baseline_s);
        previous = info;
        previous_monotonic_ns = now_monotonic_ns;
    }
    fflush(output);
    fsync(fileno(output));
    fclose(output);
    atomic_store(&running, 0);
    shutdown(connection_fd, SHUT_RDWR);
    pthread_join(sender, NULL);
    close(connection_fd);
    return status;
}

