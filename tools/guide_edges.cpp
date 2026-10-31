// Net-net edges from iteration-0 route-guide strips (same layer, overlap or within distance d).
//
// Input  (binary, little endian): int64 n, then n records of int32 {netIdx, layerIdx, xlo, ylo, xhi, yhi},
//        sorted by netIdx.
// Output (binary): int64 m, then m records {uint32 u, uint32 v, float area, uint32 layerMask, uint32 stripPairs}
//        with u < v. area = summed overlap of strip pairs on the track lattice, in DBU^2:
//        (ovx + pitch) * (ovy + pitch) where ovx/ovy are closed-interval overlaps (0 when only within d).
//
// Usage: guide_edges <strips.bin> <edges.bin> <dDBU> <pitchL0> <pitchL1> ...
// Threads: OMP_NUM_THREADS.
#include <boost/geometry.hpp>
#include <boost/geometry/index/rtree.hpp>
#include <omp.h>

#include <algorithm>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <unordered_map>
#include <vector>

namespace bg = boost::geometry;
namespace bgi = boost::geometry::index;
using Point = bg::model::point<int64_t, 2, bg::cs::cartesian>;
using Box = bg::model::box<Point>;
using Value = std::pair<Box, uint32_t>;  // box, strip index

struct Strip {
    int32_t net, layer, xlo, ylo, xhi, yhi;
};
struct Edge {
    uint32_t u, v;
    float area;
    uint32_t layerMask, stripPairs;
};
struct Acc {
    double area = 0;
    uint32_t mask = 0, pairs = 0;
};

int main(int argc, char** argv) {
    if (argc < 5) {
        fprintf(stderr, "usage: %s strips.bin edges.bin dDBU pitch0 [pitch1 ...]\n", argv[0]);
        return 1;
    }
    const int64_t d = atoll(argv[3]);
    std::vector<int64_t> pitch;
    for (int i = 4; i < argc; ++i) pitch.push_back(atoll(argv[i]));

    FILE* f = fopen(argv[1], "rb");
    int64_t n;
    if (!f || fread(&n, 8, 1, f) != 1) return 2;
    std::vector<Strip> s(n);
    if (fread(s.data(), sizeof(Strip), n, f) != (size_t)n) return 3;
    fclose(f);

    int nLayers = 0;
    for (const auto& x : s) nLayers = std::max(nLayers, x.layer + 1);
    if ((int)pitch.size() < nLayers) {
        fprintf(stderr, "need %d pitches\n", nLayers);
        return 4;
    }
    std::vector<std::vector<Value>> perLayer(nLayers);
    for (uint32_t i = 0; i < n; ++i)
        perLayer[s[i].layer].push_back({Box(Point(s[i].xlo, s[i].ylo), Point(s[i].xhi, s[i].yhi)), i});
    std::vector<bgi::rtree<Value, bgi::quadratic<16>>> trees;
    for (auto& v : perLayer) trees.emplace_back(v.begin(), v.end());  // packing bulk load
    fprintf(stderr, "loaded %ld strips on %d layers\n", (long)n, nLayers);

    // net -> [begin, end) strip range
    std::vector<int64_t> starts;
    for (int64_t i = 0; i < n; ++i)
        if (i == 0 || s[i].net != s[i - 1].net) starts.push_back(i);
    starts.push_back(n);
    const int64_t nNets = (int64_t)starts.size() - 1;

    int nt = omp_get_max_threads();
    std::vector<std::vector<Edge>> out(nt);
#pragma omp parallel
    {
        std::vector<Value> hits;
        std::unordered_map<uint32_t, Acc> acc;
        auto& mine = out[omp_get_thread_num()];
#pragma omp for schedule(dynamic, 64)
        for (int64_t k = 0; k < nNets; ++k) {
            acc.clear();
            const uint32_t a = s[starts[k]].net;
            for (int64_t i = starts[k]; i < starts[k + 1]; ++i) {
                const Strip& q = s[i];
                hits.clear();
                Box qb(Point(q.xlo - d, q.ylo - d), Point(q.xhi + d, q.yhi + d));
                trees[q.layer].query(bgi::intersects(qb), std::back_inserter(hits));
                const int64_t p = pitch[q.layer];
                for (const auto& h : hits) {
                    const Strip& o = s[h.second];
                    if ((uint32_t)o.net <= a) continue;  // each strip pair once, from the smaller net
                    int64_t ovx = std::min<int64_t>(q.xhi, o.xhi) - std::max<int64_t>(q.xlo, o.xlo);
                    int64_t ovy = std::min<int64_t>(q.yhi, o.yhi) - std::max<int64_t>(q.ylo, o.ylo);
                    double area = (ovx >= 0 && ovy >= 0) ? double(ovx + p) * double(ovy + p) : 0.0;
                    Acc& e = acc[o.net];
                    e.area += area;
                    e.mask |= 1u << q.layer;
                    e.pairs += 1;
                }
            }
            for (const auto& kv : acc) mine.push_back({a, kv.first, (float)kv.second.area, kv.second.mask, kv.second.pairs});
        }
    }
    int64_t m = 0;
    for (auto& v : out) m += v.size();
    FILE* g = fopen(argv[2], "wb");
    fwrite(&m, 8, 1, g);
    for (auto& v : out) fwrite(v.data(), sizeof(Edge), v.size(), g);
    fclose(g);
    fprintf(stderr, "wrote %ld edges among %ld nets\n", (long)m, (long)nNets);
    return 0;
}
