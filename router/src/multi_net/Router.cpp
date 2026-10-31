#include "Router.h"
#include "Scheduler.h"

#include <atomic>
#include <cstdlib>

const MTStat& MTStat::operator+=(const MTStat& rhs) {
    auto dur = rhs.durations;
    std::sort(dur.begin(), dur.end());
    if (durations.size() < dur.size()) {
        durations.resize(dur.size(), 0.0);
    }
    for (int i = 0; i < dur.size(); ++i) {
        durations[i] += dur[i];
    }
    return *this;
}

ostream& operator<<(ostream& os, const MTStat mtStat) {
    double minDur = std::numeric_limits<double>::max(), maxDur = 0.0, avgDur = 0.0;
    for (double dur : mtStat.durations) {
        minDur = min(minDur, dur);
        maxDur = max(maxDur, dur);
        avgDur += dur;
    }
    avgDur /= mtStat.durations.size();
    os << "#threads=" << mtStat.durations.size() << " (dur: min=" << minDur << ", max=" << maxDur << ", avg=" << avgDur
       << ")";
    return os;
}

namespace {

struct NetCensusRecord {
    int iter, batchId, netIdx, estimatedNumOfVertices, status;
    double t_maze_ms;
};

// runJobsMT spawns a fresh std::thread per call, so this buffer starts empty for every
// batch. It is drained on thread exit rather than by the caller, because the maze lambda
// only sees jobIdx, never the threadIdx runJobsMT uses internally -- thread-exit is the
// only hook available to flush per-thread data back out. Destruction of thread_locals
// happens-before std::thread::join() returns, so by the time Router::route() moves on to
// the next batch, this batch's rows are already on disk.
struct NetCensusFlusher {
    vector<NetCensusRecord> buffer;
    ~NetCensusFlusher() {
        for (const auto& r : buffer) {
            utils::writeNetCensusRow(r.iter, r.batchId, r.netIdx, r.t_maze_ms, r.estimatedNumOfVertices, r.status);
        }
    }
};
thread_local NetCensusFlusher netCensusFlusher;

// D3 microtest regression guard: the maze-then-commit two-phase structure below already
// fully joins runJobsMT(maze) before runJobsMT(commit) starts, for every batch regardless
// of size -- so no commit can structurally leak mid-wave. This flag makes that assumption
// checkable rather than just assumed, since the microtest deliberately forces much larger
// batches than usual and that's exactly the scenario where a hidden assumption would bite.
std::atomic<bool> inCommitPhase{false};

}  // namespace

void Router::run() {
    utils::timer runTimer;
    allNetStatus.resize(database.nets.size(), db::RouteStatus::FAIL_UNPROCESSED);
    for (iter = 0; iter < db::setting.rrrIterLimit; iter++) {
        log() << std::endl;
        log() << "################################################################" << std::endl;
        log() << "Start RRR iteration " << iter << std::endl;
        log() << std::endl;
        db::routeStat.clear();
        vector<int> netsToRoute = getNetsToRoute();
        if (netsToRoute.empty()) {
            if (db::setting.multiNetVerbose >= +db::VerboseLevelT::MIDDLE) {
                log() << "No net is identified for this iteration of RRR." << std::endl;
                log() << std::endl;
            }
            break;
        }
        db::rrrIterSetting.update(iter);
        if (iter > 0) {
            // updateCost should before ripup, otherwise, violated nets have gone
            utils::timer updateCostRipupTimer;
            updateCost(netsToRoute);
            ripup(netsToRoute);
            utils::recordPhase(iter, "updateCost_ripup", updateCostRipupTimer.elapsed());
        }
        database.statHistCost();
        if (db::setting.rrrIterLimit > 1) {
            double step = (1.0 - db::setting.rrrInitVioCostDiscount) / (db::setting.rrrIterLimit - 1);
            database.setUnitVioCost(db::setting.rrrInitVioCostDiscount + step * iter);
        }
        if (db::setting.multiNetVerbose >= +db::VerboseLevelT::MIDDLE) {
            db::rrrIterSetting.print();
        }
        route(netsToRoute);
        log() << std::endl;
        log() << "Finish RRR iteration " << iter << std::endl;
        log() << "MEM: cur=" << utils::mem_use::get_current() << "MB, peak=" << utils::mem_use::get_peak() << "MB"
              << std::endl;
        if (iter == 0) {
            database.logMemCensus();
        }
        if (db::setting.microtest && iter == 0) {
            // Snapshot committed geometry right after iter0's forced-concurrent wave,
            // before iterations 1-3's rip-up-reroute can fix any collisions it caused --
            // that fixing is exactly what would hide the thing this microtest measures.
            database.writeRoutedGeomCSV(db::setting.outputFile + ".iter0.routedgeom.csv");
        }
        if (db::setting.multiNetVerbose >= +db::VerboseLevelT::MIDDLE) {
            printStat(db::setting.rrrWriteEachIter);
        }
        if (db::setting.rrrWriteEachIter) {
            std::string fn = "iter" + std::to_string(iter) + "_" + db::setting.outputFile;
            printlog("Write result of RRR iter", iter, "to", fn, "...");
            finish();
            database.writeDEF(fn);
            unfinish();
        }
    }
    if (db::setting.reportFinalUnresolvedNets) {
        std::atomic<int> nUnresolved{0};
        runJobsMT(database.nets.size(), [&](int netIdx) {
            if (UpdateDB::checkViolation(database.nets[netIdx])) {
                ++nUnresolved;
            }
        });
        log() << "D8: final unresolved nets after RRR (would-requeue count) = " << nUnresolved << " / "
              << database.nets.size() << std::endl;
    }
    finish();
    log() << std::endl;
    log() << "################################################################" << std::endl;
    log() << "Finish all RRR iterations and PostRoute" << std::endl;
    log() << "MEM: cur=" << utils::mem_use::get_current() << "MB, peak=" << utils::mem_use::get_peak() << "MB"
          << std::endl;
    if (db::setting.multiNetVerbose >= +db::VerboseLevelT::MIDDLE) {
        printStat(true);
    }
    utils::recordPhase(-1, "run_total", runTimer.elapsed());
}

vector<int> Router::getNetsToRoute() {
    vector<int> netsToRoute;
    _netsCost.clear();
    if (iter == 0) {
        for (int i = 0; i < database.nets.size(); i++) {
            // if (database.nets[i].getName() == "net8984") netsToRoute.push_back(i);
            netsToRoute.push_back(i);
            _netsCost.push_back(0);
        }
    } else {
        for (auto& net : database.nets) {
            if (UpdateDB::checkViolation(net)) {
                netsToRoute.push_back(net.idx);
                _netsCost.push_back(UpdateDB::getNetVioCost(net));
            }
        }
    }

    return netsToRoute;
}

void Router::ripup(const vector<int>& netsToRoute) {
    for (auto netIdx : netsToRoute) {
        UpdateDB::clearRouteResult(database.nets[netIdx]);
        allNetStatus[netIdx] = db::RouteStatus::FAIL_UNPROCESSED;
    }
}

void Router::updateCost(const vector<int>& netsToRoute) {
    database.addHistCost();
    database.fadeHistCost(netsToRoute);
}

void Router::routeSubset(const vector<int>& netsToRoute,
                          int& iBatch,
                          MTStat& allMazeMT,
                          MTStat& allCommitMT,
                          MTStat& allGetViaTypesMT,
                          MTStat& allCommitViaTypesMT) {
    if (netsToRoute.empty()) return;

    // init SingleNetRouters
    vector<SingleNetRouter> routers;
    routers.reserve(netsToRoute.size());
    for (int netIdx : netsToRoute) {
        routers.emplace_back(database.nets[netIdx]);
    }

    // pre route
    auto preMT = runJobsMT(netsToRoute.size(), [&](int netIdx) { routers[netIdx].preRoute(); });
    if (db::setting.multiNetVerbose >= +db::VerboseLevelT::MIDDLE) {
        printlog("preMT", preMT);
        printStat();
    }

    // D7/D9: seed hist cost from route-guide overlap alone, before any maze routing or
    // scheduling happens -- this is the "information available at t=0" experiment, in
    // contrast to D6's oracle warm-start from a completed run's final congestion state.
    // D9: when grOverflowSeedPriorityOnly is set, restrict the overlap population to the
    // predicted-expensive subset (priorityNetIdx) instead of all nets -- D7 alone found
    // that raw design-wide overlap flags almost everywhere; overlap among nets we already
    // believe are likely troublesome should be a much sparser, more targeted signal.
    if (iter == 0 && db::setting.grOverflowSeed) {
        vector<std::pair<int, db::BoxOnLayer>> netGuideBoxes;
        for (const auto& router : routers) {
            if (db::setting.grOverflowSeedPriorityOnly && !db::setting.priorityNetIdx.count(router.dbNet.idx)) {
                continue;
            }
            for (const auto& box : router.localNet.routeGuides) {
                netGuideBoxes.emplace_back(router.dbNet.idx, box);
            }
        }
        database.seedHistCostFromGuideOverlap(netGuideBoxes);
    }

    // schedule
    if (db::setting.multiNetVerbose >= +db::VerboseLevelT::MIDDLE) {
        log() << "Start multi-thread scheduling. There are " << netsToRoute.size() << " nets to route." << std::endl;
    }
    Scheduler scheduler(routers, iter);
    utils::timer scheduleTimer;
    const vector<vector<int>>& batches = scheduler.schedule();
    utils::recordPhase(iter, "schedule", scheduleTimer.elapsed());
    if (db::setting.multiNetVerbose >= +db::VerboseLevelT::MIDDLE) {
        log() << "Finish multi-thread scheduling" << ((db::setting.numThreads == 0) ? " using simple mode" : "")
              << ". There will be " << batches.size() << " batches." << std::endl;
        log() << std::endl;
    }

    // maze route and commit DB by batch
    for (const vector<int>& batch : batches) {
        // 1 maze route
        auto mazeMT = runJobsMT(batch.size(), [&](int jobIdx) {
            if (inCommitPhase) {
                // Release builds compile out assert() (-DNDEBUG); this guard must fire
                // regardless of build type, since it's checking a correctness invariant
                // the D3 microtest depends on, not a debug-only sanity check.
                log() << "FATAL: mazeRoute() ran while a commit was in flight" << std::endl;
                std::abort();
            }
            auto& router = routers[batch[jobIdx]];
            utils::timer netTimer;
            router.mazeRoute();
            double t_maze_ms = netTimer.elapsed() * 1000.0;
            allNetStatus[router.dbNet.idx] = router.status;
            netCensusFlusher.buffer.push_back({iter, iBatch, router.dbNet.idx,
                                                router.localNet.estimatedNumOfVertices,
                                                router.status._to_integral(), t_maze_ms});
        });
        allMazeMT += mazeMT;
        // 2 commit nets to DB
        inCommitPhase = true;
        auto commitMT = runJobsMT(batch.size(), [&](int jobIdx) {
            auto& router = routers[batch[jobIdx]];
            if (!db::isSucc(router.status)) return;
            router.commitNetToDB();
        });
        inCommitPhase = false;
        allCommitMT += commitMT;
        // 3 get via types
        allGetViaTypesMT += runJobsMT(batch.size(), [&](int jobIdx) {
            auto& router = routers[batch[jobIdx]];
            if (!db::isSucc(router.status)) return;
            PostRoute postRoute(router.dbNet);
            postRoute.getViaTypes();
        });
        allCommitViaTypesMT += runJobsMT(batch.size(), [&](int jobIdx) {
            auto& router = routers[batch[jobIdx]];
            if (!db::isSucc(router.status)) return;
            UpdateDB::commitViaTypes(router.dbNet);
        });
        // 4 stat
        if (db::setting.multiNetVerbose >= +db::VerboseLevelT::HIGH && db::setting.numThreads != 0) {
            int maxNumVertices = 0;
            for (int i : batch) maxNumVertices = std::max(maxNumVertices, routers[i].localNet.estimatedNumOfVertices);
            log() << "Batch " << iBatch << " done: size=" << batch.size() << ", mazeMT " << mazeMT << ", commitMT "
                  << commitMT << ", peakM=" << utils::mem_use::get_peak() << ", maxV=" << maxNumVertices << std::endl;
        }
        iBatch++;
    }
}

void Router::route(const vector<int>& netsToRoute) {
    utils::timer routeTimer;
    int iBatch = 0;
    MTStat allMazeMT, allCommitMT, allGetViaTypesMT, allCommitViaTypesMT;

    // D5 phase-2: fully resolve+commit the priority (e.g. oracle-persistent) nets as
    // their own sequential sub-phase before scheduling anyone else, so no ordinary net
    // can ever commit geometry ahead of an unresolved priority net. Only applies to
    // iter 0, matching the D5 experiment's scope (see Setting.h).
    if (iter == 0 && db::setting.priorityNetsTwoPhase && !db::setting.priorityNetIdx.empty()) {
        vector<int> firstPhase, secondPhase;
        for (int netIdx : netsToRoute) {
            if (db::setting.priorityNetIdx.count(netIdx)) {
                firstPhase.push_back(netIdx);
            } else {
                secondPhase.push_back(netIdx);
            }
        }
        if (db::setting.multiNetVerbose >= +db::VerboseLevelT::MIDDLE) {
            log() << "D5 two-phase: " << firstPhase.size() << " priority nets first, then "
                  << secondPhase.size() << " ordinary nets." << std::endl;
        }
        routeSubset(firstPhase, iBatch, allMazeMT, allCommitMT, allGetViaTypesMT, allCommitViaTypesMT);
        routeSubset(secondPhase, iBatch, allMazeMT, allCommitMT, allGetViaTypesMT, allCommitViaTypesMT);
    } else {
        routeSubset(netsToRoute, iBatch, allMazeMT, allCommitMT, allGetViaTypesMT, allCommitViaTypesMT);
    }

    if (db::setting.multiNetVerbose >= +db::VerboseLevelT::MIDDLE) {
        printlog("allMazeMT", allMazeMT);
        printlog("allCommitMT", allCommitMT);
        printlog("allGetViaTypesMT", allGetViaTypesMT);
        printlog("allCommitViaTypesMT", allCommitViaTypesMT);
    }
    utils::recordPhase(iter, "route_total", routeTimer.elapsed());
}

void Router::finish() {
    PostScheduler postScheduler(database.nets);
    utils::timer postSchedulerTimer;
    const vector<vector<int>>& batches = postScheduler.schedule();
    utils::recordPhase(iter, "postScheduler", postSchedulerTimer.elapsed());
    if (db::setting.multiNetVerbose >= +db::VerboseLevelT::MIDDLE) {
        printlog("There will be", batches.size(), "batches for getting via types.");
    }
    // 1. redo min area handling
    MTStat allPostMaze2MT;
    for (const vector<int>& batch : batches) {
        runJobsMT(batch.size(), [&](int jobIdx) {
            int netIdx = batch[jobIdx];
            if (!db::isSucc(allNetStatus[netIdx])) return;
            UpdateDB::clearMinAreaRouteResult(database.nets[netIdx]);
        });
        allPostMaze2MT += runJobsMT(batch.size(), [&](int jobIdx) {
            int netIdx = batch[jobIdx];
            if (!db::isSucc(allNetStatus[netIdx])) return;
            PostMazeRoute(database.nets[netIdx]).run2();
        });
        runJobsMT(batch.size(), [&](int jobIdx) {
            int netIdx = batch[jobIdx];
            if (!db::isSucc(allNetStatus[netIdx])) return;
            UpdateDB::commitMinAreaRouteResult(database.nets[netIdx]);
        });
    }
    if (db::setting.multiNetVerbose >= +db::VerboseLevelT::MIDDLE) {
        printlog("allPostMaze2MT", allPostMaze2MT);
    }
    // 2. get via types again
    for (int iter = 0; iter < db::setting.multiNetSelectViaTypesIter; iter++) {
        MTStat allGetViaTypesMT, allCommitViaTypesMT;
        for (const vector<int>& batch : batches) {
            allGetViaTypesMT += runJobsMT(batch.size(), [&](int jobIdx) {
                int netIdx = batch[jobIdx];
                if (!db::isSucc(allNetStatus[netIdx])) return;
                PostRoute postRoute(database.nets[netIdx]);
                if (iter == 0) postRoute.considerViaViaVio = false;
                postRoute.getViaTypes();
            });
            allCommitViaTypesMT += runJobsMT(batch.size(), [&](int jobIdx) {
                int netIdx = batch[jobIdx];
                if (!db::isSucc(allNetStatus[netIdx])) return;
                UpdateDB::commitViaTypes(database.nets[netIdx]);
            });
        }
        if (db::setting.multiNetVerbose >= +db::VerboseLevelT::MIDDLE) {
            printlog("allGetViaTypesMT", allGetViaTypesMT);
            printlog("allCommitViaTypesMT", allCommitViaTypesMT);
        }
    }
    // 3. post route
    auto postMT = runJobsMT(database.nets.size(), [&](int netIdx) {
        if (!db::isSucc(allNetStatus[netIdx])) return;
        PostRoute postRoute(database.nets[netIdx]);
        postRoute.run();
    });
    if (db::setting.multiNetVerbose >= +db::VerboseLevelT::MIDDLE) {
        printlog("postMT", postMT);
    }
    // final open fix
    if (db::setting.fixOpenBySST) {
        int count = 0;
        for (auto& net : database.nets) {
            if (net.defWireSegments.empty() && net.numOfPins() > 1) {
                connectBySTT(net);
                count++;
            }
        }
        if (count > 0) log() << "#nets connected by STT: " << count << std::endl;
    }
}

void Router::unfinish() {
    runJobsMT(database.nets.size(), [&](int netIdx) { database.nets[netIdx].clearPostRouteResult(); });
}

void Router::printStat(bool major) {
    log() << std::endl;
    log() << "----------------------------------------------------------------" << std::endl;
    db::routeStat.print();
    if (major) {
        database.printAllUsageAndVio();
    }
    log() << "----------------------------------------------------------------" << std::endl;
    log() << std::endl;
}
