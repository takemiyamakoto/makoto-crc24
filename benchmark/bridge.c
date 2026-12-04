// The compiler supplies the implementation and the mapping to its Core symbols.
#define _POSIX_C_SOURCE 200809L
#include <time.h>
#include <stdlib.h>
#ifdef __APPLE__
#include <pthread.h>
#endif
#define main makoto_package_main
#include "program.c"
#undef main
#include "ids.h"

uint32_t port_new(void) { return CRC_NEW(); }
uint32_t port_init(uint32_t seed) { return CRC_INIT(seed); }
uint64_t port_finish(uint32_t state) { return CRC_FINISH(state); }

uint32_t port_update(uint32_t state, const uint8_t *bytes, size_t size) {
    mk_slice_uint8_t src = {(uint8_t *)bytes, size};
    return CRC_UPDATE(state, &src);
}

uint64_t port_hash(uint32_t seed, const uint8_t *bytes, size_t size, size_t chunk) {
    (void)seed;
    (void)chunk;
    mk_slice_uint8_t src = {(uint8_t *)bytes, size};
    return CRC_HASH_RAW(&src);
}

uint64_t port_stream(uint32_t seed, const uint8_t *bytes, size_t size, size_t chunk) {
    uint32_t state = CRC_INIT(seed);
    while (size > 0) {
        size_t n = size < chunk ? size : chunk;
        state = port_update(state, bytes, n);
        size -= n;
        bytes += n;
    }
    return CRC_FINISH(state);
}

uint64_t thread_cpu_ns(void) {
    struct timespec t;
    if (clock_gettime(CLOCK_THREAD_CPUTIME_ID, &t) != 0) abort();
    return (uint64_t)t.tv_sec * UINT64_C(1000000000) + (uint64_t)t.tv_nsec;
}

void prepare_thread(void) {
#ifdef __APPLE__
    if (pthread_set_qos_class_self_np(QOS_CLASS_USER_INITIATED, 0) != 0) abort();
#endif
}
