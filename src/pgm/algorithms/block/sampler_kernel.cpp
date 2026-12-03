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
    const double* uniforms, double remaining,
    const double* const* row_cdf, const double* const* row_logq,
    const int64_t* context_offsets, const int64_t* context_positions,
    const int64_t* context_strides,
    int64_t* states, double* logq, uint8_t* zeros) {
    if (std::fegetround() != FE_TONEAREST) return 2;
    const double deadline = now_s() + remaining;
    int64_t max_card = 1;
    for (int64_t s = 0; s < ns; ++s) max_card = std::max(max_card, cards[s]);
    std::vector<double> L(max_card), p(max_card);
    for (int64_t s = ns; s-- > 0;) {
        if (now_s() >= deadline) return 1;
        if (std::fegetround() != FE_TONEAREST) return 2;
        const auto n = cards[s], v = variables[s];
        for (int64_t row = 0; row < batch; ++row) {
            if ((row & 63) == 0 && now_s() >= deadline) return 1;
            if (row_cdf[s]) {
                int64_t context = 0;
                for (int64_t j = context_offsets[s]; j < context_offsets[s + 1]; ++j)
                    context += states[row * nv + context_positions[j]] * context_strides[j];
                const double* cdf = row_cdf[s] + context * (n + 1);
                const double* lq = row_logq[s] + context * n;
                const double r = uniforms[s * batch + row] * cdf[n - 1];
                int64_t chosen = std::upper_bound(cdf, cdf + n, r) - cdf;
                chosen = std::min(chosen, n - 1);
                if (!std::isfinite(lq[chosen])) chosen = std::max_element(lq, lq + n) - lq;
                states[row * nv + v] = chosen;
                logq[row] += lq[chosen]; zeros[row] |= cdf[n] != 0.0;
                continue;
            }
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

// Lower a planned conditional row table using exactly the sampling arithmetic.
extern "C" int pgm_compile_rows(int64_t n, int64_t contexts, int64_t nv,
    int64_t nt, const double* const* tables, const int64_t* table_sizes,
    const int64_t* variable_strides, const int64_t* term_offsets,
    const int64_t* positions, const int64_t* strides,
    int64_t nc, const int64_t* context_positions, const int64_t* context_cards,
    double remaining, double* cdf, double* lq) {
    if (std::fegetround() != FE_TONEAREST) return 2;
    const double deadline = now_s() + remaining;
    std::vector<int64_t> states(nv, 0);
    std::vector<double> L(n), p(n);
    for (int64_t row = 0; row < contexts; ++row) {
        if ((row & 63) == 0 && now_s() >= deadline) return 1;
        int64_t code = row;
        for (int64_t j = nc; j-- > 0;) {
            states[context_positions[j]] = code % context_cards[j]; code /= context_cards[j];
        }
        std::fill(L.begin(), L.end(), 0.0);
        for (int64_t t = 0; t < nt; ++t) {
            int64_t base = 0;
            for (int64_t j = term_offsets[t]; j < term_offsets[t + 1]; ++j)
                base += states[positions[j]] * strides[j];
            for (int64_t a = 0; a < n; ++a) {
                const int64_t ix = base + a * variable_strides[t];
                if (ix < 0 || ix >= table_sizes[t]) return 3;
                L[a] += tables[t][ix];
            }
        }
        const double maximum = *std::max_element(L.begin(), L.end());
        const bool dead = !std::isfinite(maximum);
        double total = 0.0;
        for (int64_t a = 0; a < n; ++a) {
            p[a] = dead ? 1.0 / n : std::exp2(L[a] - maximum);
            if (p[a] < 0x1p-900) p[a] = 0.0;
            total += p[a]; cdf[row * (n + 1) + a] = total;
        }
        if (!(total > 0.0) || !std::isfinite(total)) return 3;
        cdf[row * (n + 1) + n] = dead;
        for (int64_t a = 0; a < n; ++a)
            lq[row * n + a] = std::log2(p[a]) - std::log2(total);
    }
    return now_s() >= deadline ? 1 : (std::fegetround() == FE_TONEAREST ? 0 : 2);
}

// The six existing certificate reductions, fused over the original row order.
// Each coordinate retains the same arithmetic expression and left-to-right
// accumulation. No parameters are fitted from the batch being accumulated.
extern "C" int pgm_batch_moments(int64_t batch, int64_t width,
    const double* X, const double* f, const double* centers, double center_X,
    double* sums) {
#pragma clang fp exceptions(ignore)
    if (std::fegetround() != FE_TONEAREST) return 2;
    std::fill(sums, sums + 6 * width, 0.0);
    for (int64_t row = 0; row < batch; ++row) {
        const double x = X[row], b = x - center_X;
#pragma clang loop vectorize(enable)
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

static double upward(double x) { return std::nextafter(x, INFINITY); }
static double h_up(double a, double b, double c, double x) {
    return upward(upward(upward(upward(a * x) * x) + upward(b * x)) + c);
}
static double bisect_excluded(double a, double b, double c, double good, double bad) {
    for (int i = 0; i < 64; ++i) {
        const double x = (good + bad) / 2;
        if (h_up(a, b, c, x) >= 0) good = x;
        else bad = x;
    }
    return good;
}

// Same conservative open exclusion as the Python reference. Approximated
// roots only locate a candidate; outward polynomial evaluation certifies it.
extern "C" int pgm_excluded(double a, double b, double c, double lo, double hi,
    double* result) {
    if (std::fegetround() != FE_TONEAREST) return -1;
    double r1, r2;
    if (a > 0) {
        const double disc = b * b - 4 * a * c;
        if (disc <= 0) return 0;
        const double r = std::sqrt(disc);
        r1 = (-b - r) / (2 * a); r2 = (-b + r) / (2 * a);
    } else if (b != 0) {
        const double root = -c / b;
        r1 = b < 0 ? root : -INFINITY; r2 = b < 0 ? INFINITY : root;
    } else {
        if (c >= 0) return 0;
        result[0] = lo; result[1] = hi; return 1;
    }
    const double left = std::max(lo, r1), right = std::min(hi, r2);
    if (right <= left) return 0;
    const double mid = (left + right) / 2;
    if (h_up(a, b, c, mid) >= 0) return 0;
    result[0] = h_up(a, b, c, lo) >= 0 ? bisect_excluded(a, b, c, lo, mid) : lo;
    result[1] = h_up(a, b, c, hi) >= 0 ? bisect_excluded(a, b, c, hi, mid) : hi;
    return std::fegetround() == FE_TONEAREST ? 1 : -1;
}

extern "C" int pgm_certificate_sets(int64_t width, const double* const* state,
    double acc, double eps, double log_term, const uint8_t* omit,
    double* lo, double* hi, int64_t* calls) {
    if (std::fegetround() != FE_TONEAREST) return 2;
    *calls = 0;
    for (int64_t j = 0; j < width; ++j) {
        if (omit[j]) { lo[j] = hi[j] = NAN; continue; }
        lo[j] = 0.0; hi[j] = 1.0;
        const double A = state[0][j], B = state[1][j], P = state[2][j],
            Q = state[3][j], Qabs = state[4][j], R = state[5][j],
            Lam = state[6][j], Psi = state[7][j];
        if (B <= 0) continue;
        const double Aup = A * (1 + acc), Bup = B * (1 + acc),
            Pup = P * (1 + acc), Rup = R * (1 + acc),
            Lamup = Lam * (1 + acc), Psiup = Psi * (1 + acc),
            Qerr = Qabs * acc * (1 + acc);
        const double cup = upward(upward(log_term * (1 + 0x1p-45)
            + upward(Lamup * eps) + upward(8 * eps * Psiup)));
        const double Aerr = upward(Aup - A), Berr = upward(Bup - B), aq = upward(2 * Rup);
        const double m0 = std::min(1.0, std::max(0.0, A / B));
        double lower = INFINITY, upper = -INFINITY;
        for (double side : {-1.0, 1.0}) {
            const double bq = upward(upward(upward(-4 * Q) + upward(4 * Qerr)) + upward(-side * B + Berr));
            const double cq = upward(upward(upward(cup + 2 * Pup) + side * A) + Aerr);
            const double rlo = side < 0 ? 0 : m0, rhi = side < 0 ? m0 : 1;
            double ex[2]; ++*calls;
            const int status = pgm_excluded(aq, bq, cq, rlo, rhi, ex);
            if (status < 0) return 2;
            if (status == 0) { lower = std::min(lower, rlo); upper = std::max(upper, rhi); }
            else {
                if (ex[0] > rlo) { lower = std::min(lower, rlo); upper = std::max(upper, ex[0]); }
                if (ex[1] < rhi) { lower = std::min(lower, ex[1]); upper = std::max(upper, rhi); }
            }
        }
        if (lower == INFINITY) { lo[j] = hi[j] = NAN; }
        else { lo[j] = std::max(0.0, std::nextafter(lower, -INFINITY)); hi[j] = std::min(1.0, upward(upper)); }
    }
    return std::fegetround() == FE_TONEAREST ? 0 : 2;
}

// A fixed dense response tape: each block index is used for both its weight
// and its retained conditional response. Source order and column order are
// supplied by the planner; all scalar expressions match the array executor.
extern "C" int pgm_dense_responses(int64_t batch, int64_t nv, int64_t width,
    int64_t blocks, const int64_t* states, const double* logq, const uint8_t* dead,
    const int64_t* offsets, const int64_t* positions, const int64_t* strides,
    const double* const* logs, const double* const* masses,
    const double* const* responses, const int64_t* sizes,
    const int64_t* starts, const int64_t* counts,
    int64_t indicators, const int64_t* indicator_groups,
    const int64_t* conditional, const uint8_t* live_blocks,
    double logcap, double exponent, double tolerance, double remaining,
    double* X, double* f, uint8_t* zeros, double* maxlog) {
    if (std::fegetround() != FE_TONEAREST) return 2;
    const double deadline = now_s() + remaining;
    std::fill(f, f + batch * width, 0.0); *maxlog = -INFINITY;
    for (int64_t row = 0; row < batch; ++row) {
        if ((row & 63) == 0 && now_s() >= deadline) return 1;
        double logz = 0.0;
        for (int64_t i = 0; i < blocks; ++i) {
            int64_t ix = 0;
            for (int64_t j = offsets[i]; j < offsets[i + 1]; ++j)
                ix += states[row * nv + positions[j]] * strides[j];
            if (ix < 0 || ix >= sizes[i]) return 3;
            logz += logs[i][ix];
            if (counts[i] && live_blocks[i] && (conditional[i] || masses[i][ix] > 0)) {
                const double g = masses[i][ix];
                for (int64_t j = 0; j < counts[i]; ++j) {
                    const double value = conditional[i] ? responses[i][ix * counts[i] + j]
                                                        : responses[i][ix * counts[i] + j] / g;
                    if (!std::isfinite(value)) return 3;
                    f[row * width + starts[i] + j] = std::min(1.0, std::max(0.0, value));
                }
            }
        }
        for (int64_t i = 0; i < indicators; ++i) {
            const auto source = indicator_groups[3 * i], start = indicator_groups[3 * i + 1], card = indicator_groups[3 * i + 2];
            const auto value = states[row * nv + source];
            if (value < 0 || value >= card) return 3;
            f[row * width + start + value] = 1.0;
        }
        const bool zero = dead[row] || !std::isfinite(logz);
        const double logX = zero ? -2000.0 : (logz - logq[row] - logcap) + exponent;
        if (!zero) *maxlog = std::max(*maxlog, logX);
        if (*maxlog > tolerance) return 4;
        X[row] = zero ? 0.0 : std::min(1.0, std::exp2(logX)); zeros[row] = zero;
    }
    return now_s() >= deadline ? 1 : (std::fegetround() == FE_TONEAREST ? 0 : 2);
}
