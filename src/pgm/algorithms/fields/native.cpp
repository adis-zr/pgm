// Adapted from the accepted path_field/joint.cpp. The only production random
// input is the operating system. The caller checks the exact table ranges,
// dyadic coefficients, support and a 2^18 observation limit before execution.
#include <algorithm>
#include <cerrno>
#include <cfenv>
#include <cfloat>
#include <cmath>
#include <cstdint>
#include <cstring>
#include <limits>
#include <sys/random.h>
#include <unistd.h>

#if !defined(__clang__) || defined(__FAST_MATH__)
#error "Use the strict Clang build"
#endif
static_assert(FLT_EVAL_METHOD == 0 && sizeof(int) == 4 && sizeof(double) == 8 &&
              std::numeric_limits<double>::is_iec559 && DBL_MANT_DIG == 53);
#pragma STDC FENV_ACCESS ON

namespace {
using Word = std::uint64_t;
enum Failure { environment = 1, entropy, ambiguity, denominator, rejection, capacity };

// Failure, excessive interruption or repeatedly short reads abort the attempt.
// Linux never waits for CRNG initialization. macOS limits getentropy to 256 B.
void fill(unsigned char *out, std::size_t bytes) {
    unsigned attempts = 0;
    while (bytes) {
        if (++attempts > 512) throw entropy;
#if defined(__linux__)
        const auto count = getrandom(out, bytes, GRND_NONBLOCK);
        if (count < 0 && errno == EINTR) continue;
        if (count <= 0) throw entropy;
#elif defined(__APPLE__)
        const auto count = std::min<std::size_t>(256, bytes);
        if (getentropy(out, count) != 0) {
            if (errno == EINTR) continue;
            throw entropy;
        }
#else
#error "No field entropy source for this host"
#endif
        out += count;
        bytes -= count;
    }
}

// Each vector lane evaluates exactly one label in original site order.
using Two = double __attribute__((ext_vector_type(2)));
inline Two load(const double *p) {
    Two t;
    std::memcpy(&t, p, sizeof(t));
    return t;
}

struct Joint {
    int n, k;
    const double *unary, *pairs, *coefficients, *support;
    const int *targets;
    int x[128]{};
    double probabilities[4 * 128];
    Word totals[8 * 128]{};
    static constexpr int batch = 8192;
    Word tape[batch];
    int cursor = batch;
    Word words = 0;
    int observations = 0;
    bool failed = false;

    Joint(int n, int k, const double *u, const double *p, const double *c,
          const double *h, const int *ids)
        : n(n), k(k), unary(u), pairs(p), coefficients(c), support(h), targets(ids) {}

    Word next() {
        if (cursor == batch) {
            fill(reinterpret_cast<unsigned char *>(tape), sizeof(tape));
            cursor = 0;
        }
        ++words;
        return tape[cursor++];
    }

    void weights(int i, double *w) const {
        Two low = load(unary + 4*i);
        Two high = load(unary + 4*i + 2);
        const double *base = pairs + 16*n*i;
        for (int j = 0; j < n; ++j) {
            const double *p = base + 16*j + 4*x[j];
            low *= load(p);
            high *= load(p + 2);
        }
        std::memcpy(w, &low, sizeof(low));
        std::memcpy(w + 2, &high, sizeof(high));
    }

    void step() {
        // Uniform site by rejection. Disjoint low 53 bits index a real cell.
        const int limit = 2048 - 2048 % n;
        Word s = next();
        for (int rejected = 0; int(s >> 53) >= limit; ++rejected) {
            if (rejected == 63) throw rejection;
            s = next();
        }
        const int i = int(s >> 53) % n;
        double w[4];
        weights(i, w);
        const double z = w[0] + w[1] + w[2] + w[3];
        const double draw = double(s & ((Word(1) << 53) - 1)) * 0x1p-53 * z;
        double prefix = w[0];
        int a = 0;
        while (a < 3) {
            if (std::abs(prefix - draw) <= 0x1p-37 * z) throw ambiguity;
            if (draw < prefix) break;
            prefix += w[++a];
        }
        x[i] = a;
    }

    void observe() {
        if (++observations > (1 << 18)) throw capacity;
        for (int i = 0; i < n; ++i) {
            double *p = probabilities + 4*i;
            weights(i, p);
            const double z = p[0] + p[1] + p[2] + p[3];
            for (int a = 0; a < 4; ++a) p[a] /= z;
        }
        for (int row = 0; row < 4*k; ++row) {
            double estimate = probabilities[4*targets[row/4] + row%4];
            const double *coef = coefficients + 4*n*row;
            for (int j = 0; j < n; ++j) {
                const double *c = coef + 4*j;
                const double *f = probabilities + 4*j;
                estimate += ((c[0]*f[0] + c[1]*f[1]) +
                             (c[2]*f[2] + c[3]*f[3])) - c[x[j]];
            }
            for (int d = 0; d < 2; ++d) {
                const double y = d ? 1. - estimate : estimate;
                const double den = y + support[row] + .25 - 0x1p-28;
                if (!(den > .20 && den < 80.)) throw denominator;
                totals[2*row + d] += Word(0x1p30 / den) + 2;
            }
        }
    }
};
}  // namespace

extern "C" {
int pgm_field_abi() { return 1; }

Joint *pgm_field_create(int n, int k, const double *u, const double *p, const double *c,
                        const double *h, const int *ids) {
    if (std::fegetround() != FE_TONEAREST || n < 1 || n > 128 || k < 1 || k > n)
        return nullptr;
    for (int i = 0; i < k; ++i)
        if (ids[i] < 0 || ids[i] >= n) return nullptr;
    try { return new Joint(n, k, u, p, c, h, ids); }
    catch (...) { return nullptr; }
}

int pgm_field_run(Joint *j, int steps, int observe, int repeats) {
    try {
        if (j->failed || std::fegetround() != FE_TONEAREST) throw environment;
        for (int r = 0; r < repeats; ++r) {
            for (int s = 0; s < steps; ++s) j->step();
            if (observe) j->observe();
        }
        return 0;
    } catch (Failure code) { j->failed = true; return code; }
      catch (...) { j->failed = true; return -1; }
}

int pgm_field_sums(Joint *j, Word *out) {
    if (j->failed) return -1;
    std::copy_n(j->totals, 8*j->k, out);
    return 0;
}
Word pgm_field_words(Joint *j) { return j->words; }
void pgm_field_delete(Joint *j) { delete j; }
}  // extern "C"
