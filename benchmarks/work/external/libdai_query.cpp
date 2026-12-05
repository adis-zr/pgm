// Benchmark adapter, libDAI 0.3.2 numerical algorithms unchanged. Supports
// UAI2014 evidence and original-coordinate queries. Omit QUERY for legacy MAR.
#include <dai/alldai.h>
#include <dai/jtree.h>
#include <dai/bp.h>
#include <cmath>
#include <cstdlib>
#include <cstring>
#include <cstdint>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <limits>
#include <memory>
#include <set>
#include <sstream>
#include <stdexcept>
extern "C" void __pgm_ir_phase(unsigned);
using namespace dai;
using namespace std;

template<class T> static T take(istream &s) {
    T x; if (!(s >> x)) throw runtime_error("truncated or invalid input"); return x;
}
static void end(istream &s) { string x; if (s >> x) throw runtime_error("trailing tokens"); }
static string quote(const string &s) {
    string out = "\"";
    for (unsigned char c: s) {
        if (c == '"' || c == '\\') out += '\\';
        if (c >= 32) out += c; else out += ' ';
    }
    return out + '"';
}
static double value(const string &s) {
    double x;
    if (s.find('/') == string::npos) {
        char *e = nullptr; x = strtod(s.c_str(), &e);
        if (e != s.c_str() + s.size()) throw runtime_error("invalid decimal factor value");
    } else {
        // GMP get_d truncates toward zero. Compare both adjacent binary64
        // values using exact rationals to implement nearest, ties to even.
        mpq_class q;
        if (mpq_set_str(q.get_mpq_t(), s.c_str(), 10) != 0 || q.get_den() == 0)
            throw runtime_error("invalid rational factor value");
        q.canonicalize();
        if (q < 0) throw runtime_error("negative factor");
        x = q.get_d();
        if (!isfinite(x)) throw runtime_error("unrepresentable factor");
        double y = nextafter(x, numeric_limits<double>::infinity());
        if (isfinite(y)) {
            mpq_class left = q - mpq_class(x), right = mpq_class(y) - q;
            uint64_t bits; memcpy(&bits, &x, sizeof(bits));
            if (left > right || (left == right && (bits & 1))) x = y;
        }
    }
    if (!isfinite(x) || x < 0) throw runtime_error("invalid factor value");
    return x;
}
static void model(const char *file, vector<Var> &vars, vector<Factor> &facs) {
    ifstream in(file); string kind = take<string>(in);
    if (kind != "MARKOV" && kind != "BAYES") throw runtime_error("not a UAI model");
    size_t n = take<size_t>(in);
    for (size_t i = 0; i < n; ++i) {
        size_t c = take<size_t>(in); if (!c) throw runtime_error("empty variable");
        vars.push_back(Var(i, c));
    }
    size_t nf = take<size_t>(in);
    vector<vector<Var>> scopes(nf);
    for (size_t i = 0; i < nf; ++i) {
        size_t k = take<size_t>(in); set<size_t> seen;
        for (size_t j = 0; j < k; ++j) {
            size_t v = take<size_t>(in);
            if (v >= n || !seen.insert(v).second) throw runtime_error("invalid scope");
            scopes[i].push_back(vars[v]);
        }
    }
    for (const auto &scope: scopes) {
        Factor f(VarSet(scope.begin(), scope.end(), scope.size()), 0.0);
        Permute perm(scope, true); // UAI last index fastest -> libDAI first fastest.
        size_t k = take<size_t>(in);
        if (k != f.nrStates()) throw runtime_error("factor cardinality differs");
        for (size_t j = 0; j < k; ++j) f.set(perm.convertLinearIndex(j), value(take<string>(in)));
        facs.push_back(f);
    }
    end(in);
}
static int solve(int argc, char **argv) {
    __pgm_ir_phase(1);
    vector<Var> vars; vector<Factor> facs;
    model(argv[1], vars, facs);
    map<size_t, size_t> ev;
    { ifstream in(argv[2]); size_t n = take<size_t>(in);
      for (size_t i = 0; i < n; ++i) {
          size_t v = take<size_t>(in), s = take<size_t>(in);
          if (v >= vars.size() || s >= vars[v].states() || ev.count(v)) throw runtime_error("invalid evidence");
          ev[v] = s;
      } end(in); }
    vector<pair<size_t,size_t>> queries;
    if (argc == 7) {
        ifstream in(argv[6]); size_t n = take<size_t>(in); set<pair<size_t,size_t>> seen;
        for (size_t i = 0; i < n; ++i) {
            size_t v = take<size_t>(in), s = take<size_t>(in);
            if (v >= vars.size() || s >= vars[v].states() || !seen.insert({v,s}).second) throw runtime_error("invalid query");
            queries.push_back({v,s});
        } end(in);
    } else for (size_t v = 0; v < vars.size(); ++v)
        for (size_t s = 0; s < vars[v].states(); ++s) queries.push_back({v,s});
    __pgm_ir_phase(2);
    FactorGraph fg(facs); vector<Factor> clamped;
    for (size_t i = 0; i < fg.nrFactors(); ++i) {
        Factor f = fg.factor(i);
        for (const auto &e: ev) if (f.vars().contains(vars[e.first])) f = f.slice(VarSet(vars[e.first]), e.second);
        if (f.vars().size()) clamped.push_back(f);
        else if (f[0] == 0) {
            __pgm_ir_phase(7);
            ofstream(argv[4]) << "{\"status\":\"ZERO_PARTITION\"}\n";
            __pgm_ir_phase(9); return 5;
        }
    }
    set<size_t> present;
    for (const Factor &f: clamped) for (const Var &v: f.vars()) present.insert(v.label());
    for (const Var &v: vars) if (!ev.count(v.label()) && !present.count(v.label())) clamped.push_back(Factor(v));
    FactorGraph fgc(clamped);
    __pgm_ir_phase(3);
    rnd_seed(42); // libDAI's default seed, frozen for both measurement builds.
    unique_ptr<InfAlg> ia(newInfAlgFromString(argv[5], fgc));
    __pgm_ir_phase(4); ia->init();
    __pgm_ir_phase(5); ia->run();
    size_t iterations = ia->Iterations(); Real diff = ia->maxDiff();
    __pgm_ir_phase(6);
    map<size_t, Factor> beliefs;
    vector<double> answers;
    for (const auto &q: queries) {
        double p;
        if (ev.count(q.first)) p = (ev[q.first] == q.second);
        else {
            if (!beliefs.count(q.first)) beliefs.emplace(q.first, ia->belief(vars[q.first]));
            p = beliefs.at(q.first)[q.second];
        }
        if (!isfinite(p) || p < 0 || p > 1) throw runtime_error("invalid marginal");
        answers.push_back(p);
    }
    __pgm_ir_phase(7);
    ofstream out(argv[3]); out << setprecision(17);
    if (argc == 7) {
        out << "QUERY\n" << queries.size() << '\n';
        for (size_t i = 0; i < queries.size(); ++i) out << queries[i].first << ' ' << queries[i].second << ' ' << answers[i] << '\n';
    } else {
        out << "MAR\n" << vars.size(); size_t i = 0;
        for (const Var &v: vars) { out << ' ' << v.states(); for (size_t s = 0; s < v.states(); ++s) out << ' ' << answers[i++]; }
        out << '\n';
    }
    out.close(); if (!out) throw runtime_error("output write failed");
    // Preserve the original driver's logZ diagnostic, but charge it explicitly.
    __pgm_ir_phase(8); double logz = ia->logZ();
    __pgm_ir_phase(7);
    ofstream side(argv[4]);
    side << setprecision(17) << "{\"status\":\"COMPLETE\",\"algorithm\":" << quote(argv[5])
         << ",\"iterations\":" << iterations << ",\"maxdiff\":" << diff
         << ",\"converged\":" << ((diff >= 0 && diff <= 1e-9) ? "true" : "false")
         << ",\"logZ\":";
    if (isfinite(logz)) side << logz; else side << "null";
    side << ",\"answers\":" << answers.size() << ",\"n_vars\":" << vars.size()
         << ",\"n_evidence\":" << ev.size() << ",\"n_factors_after_clamp\":" << fgc.nrFactors() << "}\n";
    side.close(); if (!side) throw runtime_error("side output failed");
    __pgm_ir_phase(9);
    return 0;
}
int main(int argc, char **argv) {
    if (argc != 6 && argc != 7) { cerr << "usage: MODEL EVID OUTPUT SIDE ALG [QUERY]\n"; return 2; }
    try { return solve(argc, argv); }
    catch (const exception &e) {
        __pgm_ir_phase(7); ofstream(argv[4]) << "{\"status\":\"REFUSED\",\"reason\":" << quote(e.what()) << "}\n";
        cerr << e.what() << '\n'; __pgm_ir_phase(9); return 6;
    }
}
