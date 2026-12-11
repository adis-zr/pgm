// Test build only. Replace system entropy calls before including the exact
// shipped kernel. No code here or seeded option is in the wheel.
#include <array>
#include <cerrno>
#include <cstdint>
#include <cstring>
#include <sys/random.h>
#include <unistd.h>

namespace {
using U = std::uint32_t;
using W = std::uint64_t;
U rot(U x, int b) { return (x << b) | (x >> (32-b)); }
void qr(U &a, U &b, U &c, U &d) {
    a += b; d = rot(d^a, 16); c += d; b = rot(b^c, 12);
    a += b; d = rot(d^a,  8); c += d; b = rot(b^c,  7);
}

// ChaCha20 with zero initial counter and nonce, as in the independently
// implemented controls/replay_small.cpp that generated the archived oracles.
std::array<U, 16> head, block;
int position, mode;
W word() {
    if (mode == 3) return W(1) << 51;  // exact boundary at 1/4
    if (mode == 5) return ~W(0);       // every site rejected for n=3
    if (position == 16) {
        block = head;
        for (int r = 0; r < 10; ++r) {
            for (int i = 0; i < 4; ++i)
                qr(block[i], block[i+4], block[i+8], block[i+12]);
            for (int i = 0; i < 4; ++i)
                qr(block[i], block[4+(i+1)%4], block[8+(i+2)%4], block[12+(i+3)%4]);
        }
        for (int i = 0; i < 16; ++i) block[i] += head[i];
        if (++head[12] == 0) ++head[13];
        position = 0;
    }
    W value = block[position] + (W(block[position+1]) << 32);
    position += 2;
    return value;
}

int supply(void *dest, std::size_t count) {
    if (mode == 2 || mode == 6) {
        errno = mode == 2 ? EIO : EINTR;
        return -1;
    }
    if (count % sizeof(W)) return -1;
    auto *bytes = static_cast<unsigned char *>(dest);
    for (std::size_t i = 0; i < count; i += sizeof(W)) {
        W v = word();
        std::memcpy(bytes + i, &v, sizeof(v));
    }
    return 0;
}
#if defined(__linux__)
ssize_t substitute(void *dest, std::size_t n, unsigned) {
    return supply(dest, n) == 0 ? ssize_t(n) : -1;
}
#define getrandom substitute
#elif defined(__APPLE__)
#define getentropy supply
#endif
}  // namespace

#include "native.cpp"

extern "C" void select_stream(const unsigned char *key, int scenario) {
    mode = scenario;
    head = {0x61707865, 0x3320646e, 0x79622d32, 0x6b206574};
    std::memcpy(&head[4], key, 32);
    position = 16;
}

extern "C" int trace(Joint *chain, int burn, int stride, int take, U *out) {
    if (chain->n > 8) return -1;
    for (int r = 0; r < burn + stride*take; ++r) {
        const bool observe = r >= burn && (r - burn + 1) % stride == 0;
        int result = pgm_field_run(chain, 1, observe, 1);
        if (result) return result;
        U state = 0;
        for (int j = 0; j < chain->n; ++j) state |= U(chain->x[j]) << (2*j);
        out[r] = state;
    }
    return 0;
}

extern "C" int wrong_rounding(Joint *chain) {
    const int saved = std::fegetround();
    if (std::fesetround(FE_UPWARD) != 0) return -1;
    int result = pgm_field_run(chain, 1, 1, 1);
    if (std::fesetround(saved) != 0) return -1;
    return result;
}
