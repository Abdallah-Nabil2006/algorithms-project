// Christofides' algorithm for the symmetric TSP, using LEMON's blossom
// matching for the minimum-weight perfect matching on the odd-degree vertices.
#pragma once
#include "tsplib.h"
#include <vector>

#ifdef HAVE_LEMON
#include <lemon/full_graph.h>
#include <lemon/christofides_tsp.h>
#endif

namespace tsp {

#ifdef HAVE_LEMON
struct FullCostMap {
    typedef lemon::FullGraph::Edge Key;
    typedef int Value;
    const lemon::FullGraph* g;
    const Instance* in;
    FullCostMap(const lemon::FullGraph& gg, const Instance& ii) : g(&gg), in(&ii) {}
    Value operator[](const Key& e) const { return in->d(g->id(g->u(e)), g->id(g->v(e))); }
};

inline std::vector<int> christofides(const Instance& in) {
    lemon::FullGraph g(in.n);
    FullCostMap cm(g, in);
    lemon::ChristofidesTsp<FullCostMap> alg(g, cm);
    alg.run();
    std::vector<int> t;
    t.reserve(in.n);
    for (auto v : alg.tourNodes()) t.push_back(g.id(v));
    return t;
}
#endif

} // namespace tsp
