#include <arpa/inet.h>
#include <errno.h>
#include <math.h>
#include <pthread.h>
#include <signal.h>
#include <stdatomic.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/socket.h>
#include <sys/time.h>
#include <time.h>
#include <unistd.h>

static volatile sig_atomic_t running = 1;
static atomic_int count_udp = 0;
static atomic_ullong received_packets = 0;
static atomic_ullong received_bytes = 0;
static atomic_ullong attack_start_monotonic_ns = 0;
static uint64_t interval_ns = 0;
static size_t interval_count = 0;
static atomic_ullong *interval_packets = NULL;
static atomic_ullong *interval_bytes = NULL;
static const char *summary_path = NULL;
static const char *intervals_path = NULL;
static uint64_t experiment_start_epoch_ns = 0;
static uint64_t treatment_start_epoch_ns = 0;
static uint64_t attack_end_epoch_ns = 0;
static double attack_duration_s = 0;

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
    struct timespec target = {
        .tv_sec = (time_t)(target_ns / 1000000000ULL),
        .tv_nsec = (long)(target_ns % 1000000000ULL),
    };
    while (clock_nanosleep(CLOCK_REALTIME, TIMER_ABSTIME, &target, NULL) == EINTR) {}
}

static void wait_until_monotonic(uint64_t target_ns) {
    struct timespec target = {
        .tv_sec = (time_t)(target_ns / 1000000000ULL),
        .tv_nsec = (long)(target_ns % 1000000000ULL),
    };
    while (clock_nanosleep(CLOCK_MONOTONIC, TIMER_ABSTIME, &target, NULL) == EINTR) {}
}

static void stop_handler(int signal_number) {
    (void)signal_number;
    running = 0;
}

static int listener(int type, int port) {
    int fd = socket(AF_INET, type, 0);
    int enabled = 1;
    setsockopt(fd, SOL_SOCKET, SO_REUSEADDR, &enabled, sizeof(enabled));
    struct sockaddr_in address = {
        .sin_family = AF_INET,
        .sin_addr.s_addr = htonl(INADDR_ANY),
        .sin_port = htons(port),
    };
    if (bind(fd, (struct sockaddr *)&address, sizeof(address)) != 0) {
        perror("bind");
        exit(2);
    }
    return fd;
}

static void *udp_sink(void *unused) {
    (void)unused;
    int fd = listener(SOCK_DGRAM, 9000);
    struct timeval timeout = {.tv_sec = 0, .tv_usec = 100000};
    setsockopt(fd, SOL_SOCKET, SO_RCVTIMEO, &timeout, sizeof(timeout));
    char buffer[65536];
    while (running) {
        ssize_t received = recv(fd, buffer, sizeof(buffer), 0);
        if (received < 0) {
            if (errno != EINTR && errno != EAGAIN && errno != EWOULDBLOCK) perror("udp recv");
            continue;
        }
        if (!atomic_load(&count_udp)) continue;
        uint64_t now_ns = monotonic_ns();
        uint64_t start_ns = atomic_load(&attack_start_monotonic_ns);
        if (now_ns < start_ns) continue;
        size_t index = (size_t)((now_ns - start_ns) / interval_ns);
        if (index >= interval_count) index = interval_count - 1;
        atomic_fetch_add(&received_packets, 1);
        atomic_fetch_add(&received_bytes, (unsigned long long)received);
        atomic_fetch_add(&interval_packets[index], 1);
        atomic_fetch_add(&interval_bytes[index], (unsigned long long)received);
    }
    close(fd);
    return NULL;
}

static void *write_udp_evidence(void *unused) {
    (void)unused;
    wait_until_realtime(experiment_start_epoch_ns);
    uint64_t experiment_start_monotonic_ns = monotonic_ns();
    uint64_t offset_ns = treatment_start_epoch_ns - experiment_start_epoch_ns;
    uint64_t start_ns = experiment_start_monotonic_ns + offset_ns;
    uint64_t end_ns = experiment_start_monotonic_ns +
        (attack_end_epoch_ns - experiment_start_epoch_ns);
    atomic_store(&attack_start_monotonic_ns, start_ns);
    wait_until_monotonic(start_ns);
    atomic_store(&count_udp, 1);
    wait_until_monotonic(end_ns + 250000000ULL);
    atomic_store(&count_udp, 0);

    unsigned long long packets = atomic_load(&received_packets);
    unsigned long long bytes = atomic_load(&received_bytes);
    FILE *intervals = fopen(intervals_path, "w");
    if (!intervals) {
        perror("server intervals fopen");
        return NULL;
    }
    fprintf(intervals, "attack_interval_index,received_packets,received_bytes,received_pps\n");
    for (size_t index = 0; index < interval_count; index++) {
        unsigned long long count = atomic_load(&interval_packets[index]);
        unsigned long long byte_count = atomic_load(&interval_bytes[index]);
        fprintf(intervals, "%zu,%llu,%llu,%.9f\n", index, count, byte_count,
            (double)count / ((double)interval_ns / 1e9));
    }
    fflush(intervals);
    fsync(fileno(intervals));
    fclose(intervals);

    FILE *summary = fopen(summary_path, "w");
    if (!summary) {
        perror("server summary fopen");
        return NULL;
    }
    fprintf(summary,
        "{\"received_packets\":%llu,\"received_bytes\":%llu,"
        "\"attack_duration_s\":%.9f,\"received_average_pps\":%.9f,"
        "\"delivery_grace_s\":0.25}\n",
        packets, bytes, attack_duration_s, (double)packets / attack_duration_s);
    fflush(summary);
    fsync(fileno(summary));
    fclose(summary);
    return NULL;
}

int main(void) {
    signal(SIGTERM, stop_handler);
    signal(SIGINT, stop_handler);
    experiment_start_epoch_ns =
        strtoull(required_env("EXPERIMENT_START_EPOCH_NS"), NULL, 10);
    treatment_start_epoch_ns =
        strtoull(required_env("TREATMENT_START_EPOCH_NS"), NULL, 10);
    attack_end_epoch_ns =
        strtoull(required_env("ATTACK_END_EPOCH_NS"), NULL, 10);
    attack_duration_s = atof(required_env("ATTACK_DURATION_S"));
    double sample_interval_s = atof(required_env("SAMPLE_INTERVAL_S"));
    summary_path = required_env("SERVER_SUMMARY_PATH");
    intervals_path = required_env("SERVER_INTERVALS_PATH");
    if (attack_duration_s <= 0 || sample_interval_s <= 0) {
        fprintf(stderr, "Invalid server evidence timing\n");
        return 2;
    }
    interval_ns = (uint64_t)llround(sample_interval_s * 1e9);
    interval_count = (size_t)ceil(attack_duration_s / sample_interval_s);
    interval_packets = calloc(interval_count, sizeof(*interval_packets));
    interval_bytes = calloc(interval_count, sizeof(*interval_bytes));
    if (!interval_packets || !interval_bytes) {
        fprintf(stderr, "Could not allocate UDP evidence bins\n");
        return 2;
    }

    pthread_t udp_thread;
    pthread_t evidence_thread;
    pthread_create(&udp_thread, NULL, udp_sink, NULL);
    pthread_create(&evidence_thread, NULL, write_udp_evidence, NULL);
    int server = listener(SOCK_STREAM, 5201);
    if (listen(server, 8) != 0) {
        perror("listen");
        return 2;
    }
    char buffer[65536];
    while (running) {
        int client = accept(server, NULL, NULL);
        if (client < 0) {
            if (errno != EINTR) perror("accept");
            continue;
        }
        while (running) {
            ssize_t received = recv(client, buffer, sizeof(buffer), 0);
            if (received <= 0) break;
        }
        close(client);
    }
    close(server);
    pthread_join(evidence_thread, NULL);
    pthread_join(udp_thread, NULL);
    free(interval_packets);
    free(interval_bytes);
    return 0;
}
