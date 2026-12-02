// Execute a prepared sampling tape. No order, grouping or recovery decisions.
// Binary64, nearest rounding, no reassociation or fused operations. The caller
// supplies independent uniforms in the recorded reverse elimination order.
#include <algorithm>
#include <cfenv>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <vector>

static double now_s() {
    return std::chrono::duration<double>(std::chrono::steady_clock::now().time_since_epoch()).count();
}

extern "C" int pgm_sample_tape(
    int64_t ns, int64_t nv, int64_t batch, const int64_t* variables,
    const int64_t* cards, const int64_t* step_offsets,
    const double* const* tables, const int64_t* table_sizes,
    const int64_t* variable_strides, const int64_t* term_offsets,
    const int64_t* positions, const int64_t* strides,
    const double* uniforms, double deadline,
    int64_t* states, double* logq, uint8_t* zeros) {
    if (std::fegetround() != FE_TONEAREST) return 2;
    int64_t max_card = 1;
    for (int64_t s = 0; s < ns; ++s) max_card = std::max(max_card, cards[s]);
    std::vector<double> L(max_card), p(max_card);
    for (int64_t s = ns; s-- > 0;) {
        if (now_s() >= deadline) return 1;
        if (std::fegetround() != FE_TONEAREST) return 2;
        const auto n = cards[s], v = variables[s];
        for (int64_t row = 0; row < batch; ++row) {
            if ((row & 63) == 0 && now_s() >= deadline) return 1;
            std::fill(L.begin(), L.begin() + n, 0.0);
            for (int64_t t = step_offsets[s]; t < step_offsets[s + 1]; ++t) {
                int64_t base = 0;
                for (int64_t j = term_offsets[t]; j < term_offsets[t + 1]; ++j)
                    base += states[row * nv + positions[j]] * strides[j];
                for (int64_t a = 0; a < n; ++a) {
                    const int64_t ix = base + a * variable_strides[t];
                    if (ix < 0 || ix >= table_sizes[t]) return 3;
                    L[a] += tables[t][ix];
                }
            }
            const double maximum = *std::max_element(L.begin(), L.begin() + n);
            const bool dead = !std::isfinite(maximum);
            double total = 0.0;
            for (int64_t a = 0; a < n; ++a) {
                p[a] = dead ? 1.0 / n : std::exp2(L[a] - maximum);
                if (p[a] < 0x1p-900) p[a] = 0.0;
                total += p[a];
            }
            if (!(total > 0.0) || !std::isfinite(total)) return 3;
            const double r = uniforms[s * batch + row] * total;
            double c = 0.0; int64_t chosen = 0;
            for (int64_t a = 0; a < n; ++a) { c += p[a]; chosen += c <= r; }
            chosen = std::min(chosen, n - 1);
            if (p[chosen] == 0.0)
                chosen = std::max_element(p.begin(), p.begin() + n) - p.begin();
            states[row * nv + v] = chosen;
            logq[row] += std::log2(p[chosen]) - std::log2(total);
            zeros[row] |= dead;
        }
    }
    return now_s() >= deadline ? 1 : 0;
}

// The six existing certificate reductions, fused over the original row order.
// Each coordinate retains the same arithmetic expression and left-to-right
// accumulation. No parameters are fitted from the batch being accumulated.
extern "C" int pgm_batch_moments(int64_t batch, int64_t width,
    const double* X, const double* f, const double* centers, double center_X,
    double* sums) {
    if (std::fegetround() != FE_TONEAREST) return 2;
    std::fill(sums, sums + 6 * width, 0.0);
    for (int64_t row = 0; row < batch; ++row) {
        const double x = X[row], b = x - center_X;
        for (int64_t j = 0; j < width; ++j) {
            const double xf = x * f[row * width + j];
            const double a = xf - centers[j], ab = a * b;
            sums[j] += xf;
            sums[width + j] += a * a;
            sums[2 * width + j] += ab;
            sums[3 * width + j] += std::abs(ab);
            sums[4 * width + j] += x * xf;
            sums[5 * width + j] += xf * xf;
        }
    }
    return std::fegetround() == FE_TONEAREST ? 0 : 2;
}
