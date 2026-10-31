#include "GridGraph.h"

#include <fstream>

#include "../../gpu_bench/netdump_format.h"

void GridGraph::init(int nNodes) {
    conn.resize(nNodes, {-1, -1, -1, -1, -1, -1});
    edgeCost.resize(nNodes, {-1, -1, -1, -1, -1, -1});
    vertexCost.resize(nNodes, 0);

    edgeCount = 0;
}

void GridGraph::addEdge(int u, int v, EdgeDirection dir, db::CostT w) {
    if (hasEdge(u, dir)) return;

    edgeCost[u][dir] = edgeCost[v][getOppDir(dir)] = w;
    conn[u][dir] = v;
    conn[v][oppDirections[dir]] = u;

    edgeCount++;
}

int GridGraph::getPinIdx(int u) const {
    auto it = vertexToPin.find(u);
    return (it != vertexToPin.end()) ? it->second : -1;
}

void GridGraph::writeDebugFile(const std::string& fn) const {
    std::ofstream debugFile(fn);
    for (int i = 0; i < conn.size(); ++i) {
        debugFile << vertexToGridPoint[i] << " vertexC=" << getVertexCost(i) << " edgeC=" << edgeCost[i] << std::endl;
    }
}

bool switchLayer(EdgeDirection direction) { return direction == UP || direction == DOWN; }
bool wrongWay(EdgeDirection direction) { return direction == LEFT || direction == RIGHT; }
EdgeDirection getOppDir(EdgeDirection direction) { return oppDirections[direction]; }

void GridGraph::writeDump(const std::string& fn, int netIdx, int estimatedNumOfVertices) const {
    using namespace gpubench;

    NetDumpHeader header;
    header.magic = kNetDumpMagic;
    header.version = kNetDumpVersion;
    header.netIdx = netIdx;
    header.numVertices = static_cast<int32_t>(conn.size());
    header.numPins = static_cast<int32_t>(pinToVertex.size());
    header.estimatedNumOfVertices = estimatedNumOfVertices;

    std::ofstream f(fn, std::ios::binary);
    f.write(reinterpret_cast<const char*>(&header), sizeof(header));

    for (int u = 0; u < header.numVertices; ++u) {
        NetDumpVertexRecord rec{};
        rec.vertexCost = vertexCost[u];
        const db::GridPoint& up = vertexToGridPoint[u];
        rec.layerIdx = up.layerIdx;
        rec.trackIdx = up.trackIdx;
        rec.crossPointIdx = up.crossPointIdx;
        rec.pinIdx = getPinIdx(u);
        rec.minAreaFixable = minAreaFixable[u] ? 1 : 0;
        rec.isFakePin = isFakePin(u) ? 1 : 0;

        for (int d = 0; d < kNumDirections; ++d) {
            int v = conn[u][d];
            rec.conn[d] = v;
            rec.edgeCost[d] = edgeCost[u][d];

            // Precompute the same-layer length increment MazeRoute.cpp:105-116 derives
            // at search time, using the exact same condition (compare layerIdx directly,
            // not switchLayer(dir)) so this stays correct even if direction semantics
            // ever change.
            int64_t lenInc = 0;
            if (v != -1) {
                const db::GridPoint& vp = vertexToGridPoint[v];
                if (up.layerIdx == vp.layerIdx) {
                    const db::MetalLayer& layer = database.getLayer(up.layerIdx);
                    utils::IntervalT<int> cpRange = up.crossPointIdx < vp.crossPointIdx
                                                         ? utils::IntervalT<int>(up.crossPointIdx, vp.crossPointIdx)
                                                         : utils::IntervalT<int>(vp.crossPointIdx, up.crossPointIdx);
                    utils::IntervalT<int> trackRange = up.trackIdx < vp.trackIdx
                                                            ? utils::IntervalT<int>(up.trackIdx, vp.trackIdx)
                                                            : utils::IntervalT<int>(vp.trackIdx, up.trackIdx);
                    lenInc = layer.getCrossPointRangeDist(cpRange) + layer.pitch * trackRange.range();
                }
            }
            rec.lenIncrement[d] = lenInc;
        }

        f.write(reinterpret_cast<const char*>(&rec), sizeof(rec));
    }

    vector<int32_t> counts(header.numPins);
    for (int p = 0; p < header.numPins; ++p) counts[p] = static_cast<int32_t>(pinToVertex[p].size());
    f.write(reinterpret_cast<const char*>(counts.data()), counts.size() * sizeof(int32_t));
    for (int p = 0; p < header.numPins; ++p) {
        vector<int32_t> verts(pinToVertex[p].begin(), pinToVertex[p].end());
        if (!verts.empty()) f.write(reinterpret_cast<const char*>(verts.data()), verts.size() * sizeof(int32_t));
    }
}

void GridGraph::loadFromDump(const std::string& fn) {
    using namespace gpubench;

    std::ifstream f(fn, std::ios::binary);
    if (!f) {
        printlog("FATAL: cannot open net dump file", fn);
        std::abort();
    }

    NetDumpHeader header;
    f.read(reinterpret_cast<char*>(&header), sizeof(header));
    if (!f || header.magic != kNetDumpMagic || header.version != kNetDumpVersion) {
        printlog("FATAL: bad net dump header (magic/version mismatch) in", fn);
        std::abort();
    }

    init(header.numVertices);
    vertexToGridPoint.resize(header.numVertices);
    minAreaFixable.resize(header.numVertices);
    vertexToPin.clear();
    fakePins.clear();

    int edgeEndpointCount = 0;
    for (int u = 0; u < header.numVertices; ++u) {
        NetDumpVertexRecord rec;
        f.read(reinterpret_cast<char*>(&rec), sizeof(rec));

        vertexCost[u] = rec.vertexCost;
        vertexToGridPoint[u] = db::GridPoint(rec.layerIdx, rec.trackIdx, rec.crossPointIdx);
        minAreaFixable[u] = (rec.minAreaFixable != 0);
        if (rec.pinIdx != -1) vertexToPin[u] = rec.pinIdx;
        if (rec.isFakePin) fakePins.insert(u);

        for (int d = 0; d < kNumDirections; ++d) {
            conn[u][d] = rec.conn[d];
            edgeCost[u][d] = rec.edgeCost[d];
            if (rec.conn[d] != -1) edgeEndpointCount++;
        }
    }
    edgeCount = edgeEndpointCount / 2;

    pinToVertex.assign(header.numPins, {});
    vector<int32_t> counts(header.numPins);
    if (header.numPins > 0) f.read(reinterpret_cast<char*>(counts.data()), counts.size() * sizeof(int32_t));
    for (int p = 0; p < header.numPins; ++p) {
        vector<int32_t> verts(counts[p]);
        if (counts[p] > 0) f.read(reinterpret_cast<char*>(verts.data()), verts.size() * sizeof(int32_t));
        pinToVertex[p].assign(verts.begin(), verts.end());
    }

    if (!f) {
        printlog("FATAL: truncated/corrupt net dump file", fn);
        std::abort();
    }
}
