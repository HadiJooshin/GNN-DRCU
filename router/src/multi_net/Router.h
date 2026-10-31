#pragma once

#include "db/Database.h"
#include "single_net/SingleNetRouter.h"

class Router {
public:
    void run();

private:
    int iter = 0;
    vector<float> _netsCost;
    vector<db::RouteStatus> allNetStatus;

    vector<int> getNetsToRoute();
    void ripup(const vector<int>& netsToRoute);
    void updateCost(const vector<int>& netsToRoute);
    void route(const vector<int>& netsToRoute);
    // Schedules and routes (maze + commit + via types) one net subset to completion,
    // batch by batch. iBatch is threaded through so batch ids stay unique/monotonic
    // across sequential sub-phases (see D5 priorityNetsTwoPhase in route()).
    void routeSubset(const vector<int>& netIdxs,
                      int& iBatch,
                      MTStat& allMazeMT,
                      MTStat& allCommitMT,
                      MTStat& allGetViaTypesMT,
                      MTStat& allCommitViaTypesMT);
    void finish();
    void unfinish();

    void printStat(bool major = false);
};
