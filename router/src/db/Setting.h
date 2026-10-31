#pragma once

#include "global.h"

namespace db {

BETTER_ENUM(VerboseLevelT, int, LOW = 0, MIDDLE = 1, HIGH = 2);

// global setting
class Setting {
public:
    // basic
    std::string outputFile;
    int numThreads = 1;  // 0 for simple scheduling
    int tat = std::numeric_limits<int>::max();

    // multi_net
    VerboseLevelT multiNetVerbose = VerboseLevelT::HIGH;
    bool multiNetScheduleSortAll = true;
    bool multiNetScheduleSort = true;
    bool multiNetScheduleReverse = true;
    int multiNetSelectViaTypesIter = 3;
    int rrrIterLimit = 4;
    bool rrrWriteEachIter = false;
    // D3 microtest: bypass the conflict test for RRR iteration 0 only, forcing the
    // scheduler to batch (almost) all iter-0 nets into one wave, to measure real
    // concurrent-routing collisions against D2's guide-based prediction.
    bool microtest = false;
    // D4 experiment: per-net GridGraph dump for CPU-vs-GPU maze-search timing (see D0
    // table decision). Empty dumpNetGraphDir disables the hook entirely (zero overhead
    // in production runs).
    std::string dumpNetListFile;
    std::string dumpNetGraphDir;
    // D5 oracle net-priority experiment: nets named here (by db::Net::idx) are stable-
    // partitioned to the front of the RRR-iter-0 scheduling order, ahead of whatever
    // multiNetScheduleSortAll would otherwise pick, so they land in the earliest possible
    // batches instead of routing last against everyone else's committed geometry. Empty
    // priorityNetIdx (the default) disables the hook entirely -- zero overhead in
    // production runs. See Scheduler::schedule().
    std::string priorityNetsFile;
    std::unordered_set<int> priorityNetIdx;
    // D5 phase-2: instead of just nudging priority nets to the front of the shared iter-0
    // schedule (where the greedy batch-filler still interleaves ordinary nets into every
    // early batch), fully resolve and commit the priority set as its own sequential
    // sub-phase first, then schedule everyone else afterward. This is what "route them
    // first" means literally -- no ordinary net can ever commit geometry ahead of an
    // unresolved priority net. No effect unless priorityNetIdx is also set.
    bool priorityNetsTwoPhase = false;
    // D6 congestion-aware warm-start experiment: histWarmStartFile seeds the hist cost
    // maps right after db init, before RRR iter 0, from a file written by a prior run's
    // dumpHistCostFile (RouteGrid::writeHistCostCSV/loadHistCostCSV). This is the oracle
    // form -- it uses a completed run's own final congestion signal as a stand-in for
    // "perfect prediction" to test the ceiling before building any actual predictor.
    std::string dumpHistCostFile;
    std::string histWarmStartFile;
    // D7 GR-overflow seed: same warm-start effect as D6, but the congestion signal comes
    // from route-guide overlap alone -- available at t=0 from the .guide file, no prior
    // routing/oracle needed. See RouteGrid::seedHistCostFromGuideOverlap().
    bool grOverflowSeed = false;
    // Only guide-overlap counts strictly greater than this get penalized (raw overlap
    // count fires almost everywhere since route guides are deliberately wide/expanded --
    // see RouteGrid::seedHistCostFromGuideOverlap's log histogram to calibrate).
    int grOverflowThreshold = 1;
    // Injected cost per unit of overlap count in excess of grOverflowThreshold.
    double grOverflowWeight = 1.0;
    // D8: after the RRR loop ends (before finish()'s post-processing touches anything),
    // recheck every net with the same UpdateDB::checkViolation() call getNetsToRoute()
    // would use for a hypothetical next iteration, and report how many nets would still
    // be requeued. This is the actual "nets left unresolved" count -- distinct from the
    // persistent-net census, which counts rework frequency, not final outcome.
    bool reportFinalUnresolvedNets = false;
    // D9: integrate D5 (predicted-expensive nets, priorityNetIdx) with D7's mechanism --
    // instead of computing guide overlap across ALL iter-0 nets (which flagged almost
    // everywhere and made D7 net-negative), restrict the overlap computation to just the
    // predicted-expensive subset. Overlap among nets we already believe are likely to be
    // troublesome is a much sparser, more meaningful signal than raw design-wide density.
    // Requires priorityNetIdx to be non-empty (see priorityNetsFile).
    bool grOverflowSeedPriorityOnly = false;
    // Exit right after RouteGrid::seedHistCostFromGuideOverlap prints its calibration
    // histogram, before injecting anything or routing -- lets you pick grOverflowThreshold
    // for a new benchmark without paying for a full run just to see the distribution.
    bool grOverflowCalibrateOnly = false;
    // NN project (pre-route features): dump each net's name and pins (access-box summary)
    // right after db init, before any routing -- read-only, no effect on routing. Empty
    // dumpNetPinsFile disables it. exitAfterDumpNetPins skips routing entirely, so pins
    // can be added to an earlier run's dataset without re-routing the design.
    std::string dumpNetPinsFile;
    bool exitAfterDumpNetPins = false;
    double rrrInitVioCostDiscount = 0.1;
    double rrrFadeCoeff = 0.01;  // should be <= 0.5 to make sure fade/(1-fade) <= 1

    // single_net
    VerboseLevelT singleNetVerbose = VerboseLevelT::MIDDLE;
    int defaultGuideExpand = 2;  // route guide expansion in pitch for all nets
    int guideExpandIterLimit = 9;
    int diffLayerGuideVioThres = 4;
    double wrongWayPointDensity = 0.1;
    double wrongWayPenaltyCoeff = 4;  // at least weightWrongWayWirelength / weightWirelength + 1 = 3
    bool fixOpenBySST = true;

    // db
    VerboseLevelT dbVerbose = VerboseLevelT::MIDDLE;
    int maxNumWarnForEachRouteStatus = 5;
    bool dbWriteDebugFile = false;
    int dbUsePoorViaMapThres = 100000;
    double dbPoorWirePenaltyCoeff = 8;
    double dbPoorViaPenaltyCoeff = 8;
    double dbInitHistUsageForPinAccess = 0.1;
    double dbNondefaultViaPenaltyCoeff = 0.005;

    //  Metric weights of ISPD 2018 Contest
    //  Wirelength unit is M2 pitch
    //  1. basic objective
    static constexpr double weightWirelength = 0.5;
    static constexpr int weightViaNum = 2;
    //  2. routing preference
    static constexpr int weightOutOfGuideWirelength = 1;
    static constexpr int weightOutOfGuideViaNum = 1;
    static constexpr double weightOffTrackWirelength = 0.5;
    static constexpr int weightOffTrackViaNum = 1;
    static constexpr int weightWrongWayWirelength = 1;
    //  3. violation
    //  normalized by square of M2 pitch
    static constexpr int weightShortArea = 500;
    //  including wire spacing, eol spacing, cut spacing
    static constexpr int weightSpaceVioNum = 500;
    static constexpr int weightMinAreaVioNum = 500;

    void makeItSilent();
    void adapt();
};

extern Setting setting;

// setting that changes in each rrr iteration
class RrrIterSetting {
public:
    int defaultGuideExpand;
    double wrongWayPointDensity;
    bool addDiffLayerGuides;
    bool converMinAreaToOtherVio;

    void update(int iter);
    void print() const;
};

extern RrrIterSetting rrrIterSetting;

}  //   namespace db
