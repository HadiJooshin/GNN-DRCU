//
// Some logging utilities
// 1. "log() << ..." will show a time stamp first
// 2. "print(a, b, c)" is python-like print for any a, b, c that has operator<< overloaded. For example,
//      int a = 10;
//      double b = 3.14;
//      std::string c = "Gengjie";
//      print(a, b, c);
//     This code piece will show "10 3.14 Gengjie".
//

#pragma once

#include <chrono>
#include <iostream>
#include <string>

namespace utils {

// 1. Timer

class timer {
    using clock = std::chrono::high_resolution_clock;

private:
    clock::time_point _start;

public:
    timer();
    void start();
    double elapsed() const;  // seconds
};

std::ostream& operator<<(std::ostream& os, const timer& t);

// 2. Memory

class mem_use {
public:
    static double get_current();  // MB
    static double get_peak();     // MB
};

// 3. Easy print

// print(a, b, c)
inline void print() { std::cout << std::endl; }
template <typename T, typename... TAIL>
void print(const T& t, TAIL... tail) {
    std::cout << t << ' ';
    print(tail...);
}

// "log() << a << b << c" puts a time stamp in beginning
std::ostream& log(std::ostream& os = std::cout);

// "printlog(a, b, c)" puts a time stamp in beginning
template <typename... T>
void printlog(T... t) {
    log();
    print(t...);
}

template <typename... T>
void printflog(T... t) {
    log();
    printf(t...);
}

// 4. Phase timing CSV (serial-phase wall timers for GPU-offload profiling)

// opens the CSV at `path` and writes the header; `benchmark` is stamped on every row
void openPhaseTimerCSV(const std::string& path, const std::string& benchmark);
// appends one row; iter=-1 for phases not tied to an RRR iteration
void recordPhase(int iter, const std::string& phase, double wall_s);

// 5. Per-net census CSV (thread-safe append; called from maze-routing worker threads)

void openNetCensusCSV(const std::string& path);
void writeNetCensusRow(int iter, int batchId, int netIdx, double t_maze_ms, int estimatedNumOfVertices, int status);

// 6. Per-net route-guide box CSV (D1 arm B/B1/B2: the exact geometry the shipped
// scheduler's conflict test uses, raw/uninflated -- callers apply their own margin)

void openGuideBoxCSV(const std::string& path);
void writeGuideBoxRow(int iter, int netIdx, int layerIdx, long long xlo, long long ylo, long long xhi, long long yhi);

// 7. Routed-geometry CSV (D1 arm C-read/C-write: each net's final committed routed
// wire/via geometry, raw/uninflated -- callers apply their own dilation)

void openRoutedGeomCSV(const std::string& path);
void writeRoutedGeomRow(int netIdx, int layerIdx, long long xlo, long long ylo, long long xhi, long long yhi);

// 8. Per-net GridGraph dump target-set (D4 experiment: CPU-vs-GPU maze-search timing).
// Deliberately takes no db:: type, keeping utils/ decoupled from db/ (matches the
// existing layering of this file).

// Loads netListFile (one net index per line) as the dump target set; dir is where
// MazeRoute::run() writes net<idx>.bin for each dumped net. Not calling this at all
// (dumpNetGraphDir left empty) means shouldDumpNet() always returns false -- zero
// overhead in normal runs.
void openNetGraphDump(const std::string& dir, const std::string& netListFile);
// Thread-safe check-and-consume: true at most once per netIdx (erases on match), so a
// net that gets re-routed in a later RRR iteration can never silently overwrite its
// iteration-0 dump.
bool shouldDumpNet(int netIdx);
const std::string& netGraphDumpDir();

}  // namespace utils