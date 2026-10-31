#pragma once

#include "RsynService.h"
#include "RouteGrid.h"
#include "Net.h"
#include "Setting.h"
#include "Stat.h"

class MTStat {
public:
    vector<double> durations;
    MTStat(int numOfThreads = 0) : durations(numOfThreads, 0.0) {}
    const MTStat& operator+=(const MTStat& rhs);
    friend ostream& operator<<(ostream& os, const MTStat mtStat);
};

namespace db {

class Database : public RouteGrid, public NetList {
public:
    utils::BoxT<DBU> dieRegion;

    void init();
    void clear() { RouteGrid::clear(); }
    void reset() { RouteGrid::reset(); }
    void stash() { RouteGrid::stash(); }

    void writeDEFWireSegment(Net& dbNet, const utils::PointT<DBU>& u, const utils::PointT<DBU>& v, int layerIdx);
    void writeDEFVia(Net& dbNet, const utils::PointT<DBU>& point, const ViaType& viaType, int layerIdx);
    void writeDEFFillRect(Net& dbNet, const utils::BoxT<DBU>& rect, const int layerIdx);
    void writeDEF(const std::string& filename);

    // D1 arm C-read/C-write: dump each net's final committed routed wire/via geometry
    // (raw/uninflated boxes; approximation stated in the D1 memo: this reflects the
    // final state only, not the geometry as of the specific RRR iteration it was routed in)
    void writeRoutedGeomCSV(const std::string& filename) const;

    // η_hw experiment (D4): one-shot manifest of design-global state the per-net
    // GridGraph dumps don't carry (unitMinAreaVioCost + per-layer minArea constants),
    // needed only by a future GPU-side loader that has no live Database. See
    // gpu_bench/netdump_format.h for the exact (plain CSV) layout.
    void writeNetGraphManifest(const std::string& filename) const;

    // NN project: one row per pin, written right after init() (pre-route): pin access-box
    // count, layer range over all access boxes, and the largest access box. Net names are
    // the last column (ISPD names contain no commas).
    void writeNetPinsCSV(const std::string& filename) const;

    // get girdPinAccessBoxes
    // TODO: better way to differetiate same-layer and diff-layer girdPinAccessBoxes
    void getGridPinAccessBoxes(const Net& net, vector<vector<db::GridBoxOnLayer>>& gridPinAccessBoxes) const;

private:
    RsynService rsynService;

    // mark pin and obstacle occupancy on RouteGrid
    void markPinAndObsOccupancy();
    // mark off-grid vias as obstacles
    void addPinViaMetal(vector<std::pair<BoxOnLayer, int>>& fixedMetalVec);

    // init safe margin for multi-thread
    void initMTSafeMargin();

    // slice route guide polygons along track direction
    void sliceRouteGuides();

    // construct RTrees for route guides of each net
    void constructRouteGuideRTrees();
};

}  //   namespace db

extern db::Database database;

namespace std {

//  hash function for Dimension
template <>
struct hash<Dimension> {
    std::size_t operator()(const Dimension d) const { return (hash<unsigned>()(d)); }
};

//  hash function for std::tuple<typename t0, typename t1, typename t2>
template <typename t0, typename t1, typename t2>
struct hash<std::tuple<t0, t1, t2>> {
    std::size_t operator()(const std::tuple<t0, t1, t2>& t) const {
        return (hash<t0>()(std::get<0>(t)) ^ hash<t1>()(std::get<1>(t)) ^ hash<t2>()(std::get<2>(t)));
    }
};

}  // namespace std

MTStat runJobsMT(int numJobs, const std::function<void(int)>& handle);
