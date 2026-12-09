// FM41. One in-process exact sum. No engine libraries, subprocesses or hidden clocks.
#include <gmpxx.h>
#include <array>
#include <cstdint>
#include <cstring>
#include <sstream>
#include <stdexcept>
#include <string>
#include <vector>

namespace {
void require(bool ok) {
    if (!ok) throw std::runtime_error("invalid exact-sum state");
}
struct Bin {
    mpz_class u, v, total, sum;
    unsigned long small;  // Zero means use a multiple-limb multiplier.
};
struct Move { int j, step; };

std::string sum(const char *data) {
    std::istringstream input(data);
    auto integer = [&]() {
        int x = 0;
        require(bool(input >> x));
        return x;
    };
    auto weight = [&]() {
        std::string token;
        require(bool(input >> token));
        mpz_class x(token, 10);
        require(x > 0);
        return x;
    };

    const int m = integer();
    require(m >= 1 && m <= 24);
    std::vector<std::array<mpz_class, 2>> left(m);
    for (auto& row : left)
        for (auto& u : row) u = weight();
    const int a = integer(), b = integer();
    require(a >= 0 && a < m && b >= 0 && b < m);
    std::array<mpz_class, 4> extra;
    for (auto& u : extra) u = weight();

    std::vector<std::vector<Move>> incident(m);
    std::vector<std::vector<Bin>> bins(m);
    std::vector<int> key(m);
    int bin_count = 0;
    for (int j = 0; j < m; ++j) {
        int count = integer();
        require(count >= 1 && count <= 65536 - bin_count);
        bin_count += count;
        bins[j].resize(count);
        for (auto& cell : bins[j]) {
            cell.u = weight();
            cell.v = weight();
            cell.total = cell.u + cell.v;
            cell.small = cell.total.fits_ulong_p() ? cell.total.get_ui() : 0;
        }
        key[j] = integer();
        require(key[j] >= 0 && key[j] < count);
        int degree = integer();
        require(degree >= 0 && degree <= m);
        for (int k = 0; k < degree; ++k) {
            int i = integer(), stride = integer();
            require(i >= 0 && i < m && stride > -count && stride < count);
            incident[i].push_back({j, stride});
        }
    }
    std::string trailing;
    require(!(input >> trailing));

    mpz_class z = 0, left_mass = 1, mass, outside;
    std::vector<mpz_class> ones(m);
    for (auto& row : left) left_mass *= row[0];
    const uint32_t limit = 1u << m;
    uint64_t changes = 0;
    for (uint32_t t = 0; t < limit; ++t) {
        const uint32_t x = t ^ (t >> 1);
        if (t != 0) {
            const int i = __builtin_ctz(t);
            const int s = (x >> i) & 1u;
            mpz_divexact(left_mass.get_mpz_t(), left_mass.get_mpz_t(),
                         left[i][1 - s].get_mpz_t());
            left_mass *= left[i][s];
            for (Move move : incident[i]) {
                int j = move.j;
                key[j] += s ? move.step : -move.step;
                require(static_cast<unsigned>(key[j]) < bins[j].size());
            }
            changes += incident[i].size();
        }
        int offset = 2 * ((x >> a) & 1u) + ((x >> b) & 1u);
        mass = left_mass * extra[offset];
        for (int j = 0; j < m; ++j) {
            const Bin& cell = bins[j][key[j]];
            if (cell.small) mass *= cell.small;
            else mass *= cell.total;
        }
        z += mass;
        for (uint32_t bitset = x; bitset; bitset &= bitset - 1)
            ones[__builtin_ctz(bitset)] += mass;
        for (int j = 0; j < m; ++j) bins[j][key[j]].sum += mass;
    }
    require(z > 0);
    std::ostringstream result;
    result << z.get_str() << ' ';
    for (const auto& q : ones) {
        mpz_class zero = z - q;
        require(q > 0 && zero > 0);
        result << zero.get_str() << ' ' << q.get_str() << ' ';
    }
    int exclusions = 0;
    for (const auto& column : bins) {
        mpz_class zero = 0, one = 0;
        for (const auto& cell : column) {
            if (cell.sum == 0) continue;
            require(mpz_divisible_p(cell.sum.get_mpz_t(), cell.total.get_mpz_t()));
            mpz_divexact(outside.get_mpz_t(), cell.sum.get_mpz_t(), cell.total.get_mpz_t());
            mpz_addmul(zero.get_mpz_t(), outside.get_mpz_t(), cell.u.get_mpz_t());
            mpz_addmul(one.get_mpz_t(), outside.get_mpz_t(), cell.v.get_mpz_t());
            ++exclusions;
        }
        require(zero > 0 && one > 0 && zero + one == z);
        result << zero.get_str() << ' ' << one.get_str() << ' ';
    }
    result << exclusions << ' ' << changes;
    return result.str();
}
} // namespace

extern "C" int exact41(const char *data, char *out, size_t capacity) {
    try {
        const std::string result = sum(data);
        if (result.size() >= capacity) return 2;
        std::memcpy(out, result.c_str(), result.size() + 1);
        return 0;
    } catch (...) {
        return 1;
    }
}
