#include <arpa/inet.h>
#include <errno.h>
#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/socket.h>
#include <time.h>
#include <unistd.h>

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

static void wait_until(uint64_t target_ns) {
    struct timespec target = {.tv_sec = (time_t)(target_ns / 1000000000ULL), .tv_nsec = (long)(target_ns % 1000000000ULL)};
    while (clock_nanosleep(CLOCK_REALTIME, TIMER_ABSTIME, &target, NULL) == EINTR) {}
}

static void wait_until_monotonic(uint64_t target_ns) {
    struct timespec target = {.tv_sec = (time_t)(target_ns / 1000000000ULL), .tv_nsec = (long)(target_ns % 1000000000ULL)};
    while (clock_nanosleep(CLOCK_MONOTONIC, TIMER_ABSTIME, &target, NULL) == EINTR) {}
}

int main(void) {
    int attacker_id = atoi(required_env("ATTACKER_ID"));
    int active_attackers = atoi(required_env("ACTIVE_ATTACKERS"));
    double rate_pps = atof(required_env("BURST_RATE_PPS"));
    double period_s = atof(required_env("ATTACK_PERIOD_S"));
    double duty = atof(required_env("ATTACK_DUTY_CYCLE"));
    double duration_s = atof(required_env("ATTACK_DURATION_S"));
    uint64_t experiment_start_epoch_ns =
        strtoull(required_env("EXPERIMENT_START_EPOCH_NS"), NULL, 10);
    uint64_t attack_start_epoch_ns =
        strtoull(required_env("ATTACK_START_EPOCH_NS"), NULL, 10);
    uint64_t attack_end_epoch_ns =
        strtoull(required_env("ATTACK_END_EPOCH_NS"), NULL, 10);
    const char *pattern = required_env("TRAFFIC_PATTERN");
    const char *server_ip = required_env("SERVER_IP");
    const char *summary_path = required_env("ATTACK_SUMMARY_PATH");
    int packet_bytes = atoi(required_env("ATTACK_PAYLOAD_BYTES"));

    FILE *summary = fopen(summary_path, "w");
    if (!summary) {
        perror("summary fopen");
        return 2;
    }
    wait_until(experiment_start_epoch_ns);
    uint64_t experiment_start_monotonic_ns = monotonic_ns();
    uint64_t attack_offset_ns = attack_start_epoch_ns - experiment_start_epoch_ns;
    uint64_t attack_start_monotonic_ns = experiment_start_monotonic_ns + attack_offset_ns;
    uint64_t end_monotonic_ns =
        experiment_start_monotonic_ns + (attack_end_epoch_ns - experiment_start_epoch_ns);
    if (end_monotonic_ns <= attack_start_monotonic_ns) {
        fprintf(stderr, "Attack end must follow attack start\n");
        return 2;
    }

    if (attacker_id > active_attackers || strcmp(pattern, "none") == 0) {
        wait_until_monotonic(attack_start_monotonic_ns);
        uint64_t inactive_end = end_monotonic_ns;
        wait_until_monotonic(inactive_end);
        fprintf(summary,
            "{\"attacker_id\":%d,\"active\":false,\"traffic_pattern\":\"%s\"," 
            "\"sent_packets\":0,\"skipped_late_packets\":0,\"sender_average_pps\":0}\n",
            attacker_id, pattern);
        fclose(summary);
        wait_until_monotonic(inactive_end + 5000000000ULL);
        return 0;
    }
    int periodic = strcmp(pattern, "periodic") == 0;
    int constant = strcmp(pattern, "constant") == 0;
    if (rate_pps <= 0 || duration_s <= 0 || packet_bytes <= 0 || packet_bytes > 65000 ||
        (!periodic && !constant) ||
        (periodic && (period_s <= 0 || duty <= 0 || duty >= 1))) {
        fprintf(stderr, "Invalid attack parameters\n");
        return 2;
    }

    int fd = socket(AF_INET, SOCK_DGRAM, 0);
    struct sockaddr_in destination = {.sin_family = AF_INET, .sin_port = htons(9000)};
    if (inet_pton(AF_INET, server_ip, &destination.sin_addr) != 1 ||
        connect(fd, (struct sockaddr *)&destination, sizeof(destination)) != 0) {
        perror("UDP connect");
        return 2;
    }
    char *payload = malloc((size_t)packet_bytes);
    memset(payload, attacker_id, (size_t)packet_bytes);
    uint64_t spacing_ns = (uint64_t)llround(1e9 / rate_pps);
    uint64_t maximum_lateness_ns = spacing_ns * 4;
    if (maximum_lateness_ns < 1000000ULL) maximum_lateness_ns = 1000000ULL;
    uint64_t period_ns = periodic ? (uint64_t)llround(period_s * 1e9) : 0;
    int packets_per_burst = periodic ? (int)llround(rate_pps * period_s * duty) : 0;
    uint64_t sent = 0;
    uint64_t skipped_late = 0;
    wait_until_monotonic(attack_start_monotonic_ns);
    if (periodic) {
        for (uint64_t burst_start = attack_start_monotonic_ns;
             burst_start < end_monotonic_ns;
             burst_start += period_ns) {
            for (int packet = 0; packet < packets_per_burst; packet++) {
                uint64_t target = burst_start + (uint64_t)packet * spacing_ns;
                if (target >= end_monotonic_ns) break;
                wait_until_monotonic(target);
                if (monotonic_ns() > target + maximum_lateness_ns) {
                    skipped_late++;
                    continue;
                }
                if (send(fd, payload, (size_t)packet_bytes, 0) == packet_bytes) sent++;
            }
        }
    } else {
        for (uint64_t packet = 0;; packet++) {
            uint64_t target = attack_start_monotonic_ns + packet * spacing_ns;
            if (target >= end_monotonic_ns) break;
            wait_until_monotonic(target);
            if (monotonic_ns() > target + maximum_lateness_ns) {
                skipped_late++;
                continue;
            }
            if (send(fd, payload, (size_t)packet_bytes, 0) == packet_bytes) sent++;
        }
    }
    double sender_average_pps = (double)sent / duration_s;
    fprintf(summary,
        "{\"attacker_id\":%d,\"active\":true,\"traffic_pattern\":\"%s\"," 
        "\"sent_packets\":%llu,\"skipped_late_packets\":%llu,"
        "\"packets_per_burst\":%d,\"requested_burst_pps\":%.6f,"
        "\"period_s\":%.9f,\"duty_cycle\":%.9f,\"scheduled_duration_s\":%.9f,"
        "\"sender_average_pps\":%.9f}\n",
        attacker_id, pattern, (unsigned long long)sent,
        (unsigned long long)skipped_late, packets_per_burst, rate_pps,
        period_s, duty, duration_s, sender_average_pps);
    fclose(summary);
    wait_until_monotonic(end_monotonic_ns + 5000000000ULL);
    free(payload);
    close(fd);
    return 0;
}

