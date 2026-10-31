#include "log.h"

#include <fstream>
#include <iomanip>
#include <mutex>
#include <sstream>
#include <unordered_set>

#if defined(__unix__)
#include <sys/resource.h>
#include <unistd.h>
#elif defined(_WIN32)
#include <windows.h>
#include <psapi.h>
#endif

namespace utils {

timer::timer() { start(); }
void timer::start() { _start = clock::now(); }
double timer::elapsed() const { return std::chrono::duration<double>(clock::now() - _start).count(); }

timer tstamp;

std::ostream& operator<<(std::ostream& os, const timer& t) {
    std::ostringstream oss;  // seperate the impact of format
    oss << "[" << std::setprecision(3) << std::setw(8) << std::fixed << t.elapsed() << "] ";
    os << oss.str();
    return os;
}

double mem_use::get_current() {
#if defined(__unix__)
    long rss = 0L;
    FILE* fp = NULL;
    if ((fp = fopen("/proc/self/statm", "r")) == NULL) {
        return 0.0; /* Can't open? */
    }
    if (fscanf(fp, "%*s%ld", &rss) != 1) {
        fclose(fp);
        return 0.0; /* Can't read? */
    }
    fclose(fp);
    return rss * sysconf(_SC_PAGESIZE) / 1048576.0;
#elif defined(_WIN32)
    PROCESS_MEMORY_COUNTERS info;
    GetProcessMemoryInfo(GetCurrentProcess(), &info, sizeof(info));
    return info.WorkingSetSize / 1048576.0;
#else
    return 0.0;  // unknown
#endif
}

double mem_use::get_peak() {
#if defined(__unix__)
    struct rusage rusage;
    getrusage(RUSAGE_SELF, &rusage);
    return rusage.ru_maxrss / 1024.0;
#elif defined(_WIN32)
    PROCESS_MEMORY_COUNTERS info;
    GetProcessMemoryInfo(GetCurrentProcess(), &info, sizeof(info));
    return info.PeakWorkingSetSize / 1048576.0;
#else
    return 0.0;  // unknown
#endif
}

std::ostream& log(std::ostream& os) {
    os << tstamp;
    return os;
}

namespace {
std::ofstream phaseTimerCSV;
std::string phaseTimerBenchmark;
}  // namespace

void openPhaseTimerCSV(const std::string& path, const std::string& benchmark) {
    phaseTimerBenchmark = benchmark;
    phaseTimerCSV.open(path);
    phaseTimerCSV << "benchmark,iter,phase,wall_s" << std::endl;
}

void recordPhase(int iter, const std::string& phase, double wall_s) {
    if (!phaseTimerCSV.is_open()) return;
    phaseTimerCSV << phaseTimerBenchmark << "," << iter << "," << phase << "," << wall_s << std::endl;
}

namespace {
std::ofstream netCensusCSV;
std::mutex netCensusMutex;
}  // namespace

void openNetCensusCSV(const std::string& path) {
    netCensusCSV.open(path);
    netCensusCSV << "iter,batchId,netIdx,t_maze_ms,estimatedNumOfVertices,status" << std::endl;
}

void writeNetCensusRow(int iter, int batchId, int netIdx, double t_maze_ms, int estimatedNumOfVertices, int status) {
    if (!netCensusCSV.is_open()) return;
    std::lock_guard<std::mutex> lock(netCensusMutex);
    netCensusCSV << iter << "," << batchId << "," << netIdx << "," << t_maze_ms << "," << estimatedNumOfVertices
                 << "," << status << std::endl;
}

namespace {
std::ofstream guideBoxCSV;
}  // namespace

void openGuideBoxCSV(const std::string& path) {
    guideBoxCSV.open(path);
    guideBoxCSV << "iter,netIdx,layerIdx,xlo,ylo,xhi,yhi" << std::endl;
}

void writeGuideBoxRow(int iter, int netIdx, int layerIdx, long long xlo, long long ylo, long long xhi, long long yhi) {
    if (!guideBoxCSV.is_open()) return;
    guideBoxCSV << iter << "," << netIdx << "," << layerIdx << "," << xlo << "," << ylo << "," << xhi << "," << yhi
                << std::endl;
}

namespace {
std::ofstream routedGeomCSV;
}  // namespace

void openRoutedGeomCSV(const std::string& path) {
    // ofstream::open() silently fails (sets failbit, keeps the old file) if already open --
    // close first so this can be called more than once per process (e.g. the D3 microtest's
    // iter0 snapshot dump, followed by the normal end-of-run dump to a different path).
    if (routedGeomCSV.is_open()) {
        routedGeomCSV.close();
    }
    routedGeomCSV.open(path);
    routedGeomCSV << "netIdx,layerIdx,xlo,ylo,xhi,yhi" << std::endl;
}

void writeRoutedGeomRow(int netIdx, int layerIdx, long long xlo, long long ylo, long long xhi, long long yhi) {
    if (!routedGeomCSV.is_open()) return;
    routedGeomCSV << netIdx << "," << layerIdx << "," << xlo << "," << ylo << "," << xhi << "," << yhi << std::endl;
}

namespace {
std::unordered_set<int> netDumpTargets;
std::mutex netDumpMutex;
std::string netDumpDir;
}  // namespace

void openNetGraphDump(const std::string& dir, const std::string& netListFile) {
    netDumpDir = dir;
    std::ifstream in(netListFile);
    int netIdx;
    while (in >> netIdx) {
        netDumpTargets.insert(netIdx);
    }
}

bool shouldDumpNet(int netIdx) {
    std::lock_guard<std::mutex> lock(netDumpMutex);
    return netDumpTargets.erase(netIdx) > 0;
}

const std::string& netGraphDumpDir() { return netDumpDir; }

}  // namespace utils