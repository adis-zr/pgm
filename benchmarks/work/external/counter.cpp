// Optional benchmark observer. This file is compiled WITHOUT instrumentation.
#include <cstdint>
#include <cstdlib>
#include <cstdio>
#include <climits>
#include <fcntl.h>
#include <sys/mman.h>
#include <unistd.h>
#ifndef PGM_IR_COLUMNS
#error Counter catalog size must be frozen at build time
#endif
#ifndef PGM_IR_BYTE_COLUMN
#error Byte column must be supplied from the frozen catalog
#endif
static uint64_t *ledger;
static unsigned phase;
static const size_t words = 8 + 10 * PGM_IR_COLUMNS;
static void finish() { if (ledger) ledger[3] = 1; }
static void fail() { ::_exit(119); }
__attribute__((constructor(101))) static void initialize() {
    const char *dir = std::getenv("PGM_IR_LEDGER_DIR");
    if (!dir) return;
    char path[PATH_MAX];
    int n = std::snprintf(path, sizeof(path), "%s/%ld.irbin", dir, (long)::getpid());
    if (n < 0 || (size_t)n >= sizeof(path)) fail();
    int fd = ::open(path, O_CREAT | O_EXCL | O_RDWR, 0600);
    if (fd < 0 || ::ftruncate(fd, words * 8) != 0) fail();
    void *p = ::mmap(nullptr, words * 8, PROT_READ | PROT_WRITE, MAP_SHARED, fd, 0);
    ::close(fd);
    if (p == MAP_FAILED) fail();
    ledger = static_cast<uint64_t *>(p);
    ledger[0] = 0x50474d4952574f52ULL; ledger[1] = 1;
    ledger[2] = (uint64_t)::getpid(); ledger[5] = PGM_IR_COLUMNS; ledger[6] = 10;
    if (std::atexit(finish) != 0) fail();
    // Mapping remains live through subsequent C++ destructors. The harness
    // reads it only after the supervisor has reaped the complete process tree.
}
extern "C" void __pgm_ir_phase(unsigned p) {
    if (p >= 10) fail();
    phase = p;
    if (ledger) ledger[7] = p;
}
struct Weight { uint32_t column, count; };
extern "C" void __pgm_ir_hit(const Weight *weights, uint64_t n) {
    if (!ledger) return;
    uint64_t *row = ledger + 8 + phase * PGM_IR_COLUMNS;
    for (uint64_t i = 0; i != n; ++i) {
        const Weight w = weights[i];
        uint64_t before = row[w.column];
        row[w.column] += w.count;
        if (row[w.column] < before) ledger[4] = 1;
    }
}
extern "C" void __pgm_ir_bytes(uint64_t n) {
    if (!ledger) return;
    uint64_t &v = ledger[8 + phase * PGM_IR_COLUMNS + PGM_IR_BYTE_COLUMN];
    uint64_t before = v; v += n;
    if (v < before) ledger[4] = 1;
}
