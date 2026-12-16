// Local search for the symmetric TSP: nearest-neighbour construction, exact
// k-nearest-neighbour candidate lists, 2-opt with don't-look bits, and Or-opt.
#pragma once
#include "tsplib.h"
#include <random>
#include <deque>
#include <numeric>

namespace tsp {

// ---------------------------------------------------------------- neighbours
struct NeighborLists {
    int n = 0, k = 0;
    std::vector<int> idx;          // n*k nearest neighbours, sorted by distance
    const int* list(int i) const { return &idx[(size_t)i * k]; }
};

// Exact k-nearest-neighbour lists, brute force.  O(n^2 log k).
inline NeighborLists build_knn(const Instance& in, int k) {
    const int n = in.n;
    k = std::min(k, n - 1);
    NeighborLists nl;
    nl.n = n;
    nl.k = k;
    nl.idx.resize((size_t)n * k);
    std::vector<std::pair<int, int>> tmp(n - 1);
    for (int i = 0; i < n; ++i) {
        int m = 0;
        for (int j = 0; j < n; ++j)
            if (j != i) tmp[m++] = {in.d(i, j), j};
        std::partial_sort(tmp.begin(), tmp.begin() + k, tmp.end());
        for (int t = 0; t < k; ++t) nl.idx[(size_t)i * k + t] = tmp[t].second;
    }
    return nl;
}

// ---------------------------------------------------------------- helpers
inline void reverse_range(std::vector<int>& t, std::vector<int>& pos, int l, int r) {
    while (l < r) {
        int a = t[l], b = t[r];
        std::swap(t[l], t[r]);
        pos[a] = r;
        pos[b] = l;
        ++l;
        --r;
    }
}

inline void set_positions(std::vector<int>& t, std::vector<int>& pos) {
    for (int i = 0; i < (int)t.size(); ++i) pos[t[i]] = i;
}

// ---------------------------------------------------------------- construction
inline std::vector<int> nearest_neighbour(const Instance& in, int start) {
    const int n = in.n;
    std::vector<int> tour;
    tour.reserve(n);
    std::vector<char> used(n, 0);
    int cur = start;
    tour.push_back(cur);
    used[cur] = 1;
    for (int step = 1; step < n; ++step) {
        int best = -1, bestd = INT32_MAX;
        for (int j = 0; j < n; ++j) {
            if (used[j]) continue;
            int d = in.d(cur, j);
            if (d < bestd) { bestd = d; best = j; }
        }
        tour.push_back(best);
        used[best] = 1;
        cur = best;
    }
    return tour;
}

// ---------------------------------------------------------------- 2-opt
// First-improvement 2-opt restricted to neighbour lists, with don't-look bits.
// Returns true if at least one improving move was applied.
inline bool two_opt_pass(const Instance& in, const NeighborLists& nl,
                         std::vector<int>& t, std::vector<int>& pos,
                         long long& moves, long long& evals, bool use_dlb) {
    const int n = (int)t.size();
    if (n < 5) return false;
    const int k = nl.k;
    std::vector<char> dlb(n, 0), inq(n, 0);
    std::vector<int> q;
    q.reserve(n);
    for (int i = 0; i < n; ++i) { q.push_back(i); inq[i] = 1; }
    size_t head = 0;
    bool any = false;

    auto push = [&](int c) {
        if (!inq[c]) { inq[c] = 1; q.push_back(c); }
    };

    while (head < q.size()) {
        int a = q[head++];
        inq[a] = 0;
        if (use_dlb && dlb[a]) continue;
        bool improved = false;
        for (int dir = 0; dir < 2 && !improved; ++dir) {
            int b = (dir == 0) ? t[(pos[a] + 1) % n] : t[(pos[a] - 1 + n) % n];
            int dab = in.d(a, b);
            const int* nb = nl.list(a);
            for (int ii = 0; ii < k; ++ii) {
                int c = nb[ii];
                if (c == b) continue;
                int dac = in.d(a, c);
                ++evals;
                if (dac >= dab) break;               // neighbours are distance-sorted
                int cc = (dir == 0) ? t[(pos[c] + 1) % n] : t[(pos[c] - 1 + n) % n];
                if (cc == a) continue;
                int dbcc = in.d(b, cc), dccc = in.d(c, cc);
                evals += 2;
                long long delta = (long long)dac + dbcc - dab - dccc;
                if (delta < 0) {
                    int lo, hi;
                    if (dir == 0) { lo = pos[b]; hi = pos[c]; }
                    else          { lo = pos[a]; hi = pos[cc]; }
                    if (lo <= hi) reverse_range(t, pos, lo, hi);
                    else reverse_range(t, pos, hi + 1, lo - 1);
                    ++moves;
                    int affected[4] = {a, b, c, cc};
                    for (int v : affected) { dlb[v] = 0; push(v); }
                    improved = true;
                    any = true;
                    break;
                }
            }
        }
        if (!improved && use_dlb) dlb[a] = 1;
    }
    return any;
}

// ---------------------------------------------------------------- Or-opt
// Move a segment of 1..maxseg consecutive cities elsewhere (optionally reversed).
inline bool or_opt_pass(const Instance& in, const NeighborLists& nl,
                        std::vector<int>& t, std::vector<int>& pos,
                        int maxseg, long long& moves, long long& evals) {
    const int n = (int)t.size();
    if (n < 6) return false;
    bool any = false;
    const int k = nl.k;

    for (int p = 0; p < n; ++p) {
        for (int len = 1; len <= maxseg && p + len < n; ++len) {
            int p_prev = t[(p - 1 + n) % n];
            int seg_first = t[p];
            int seg_last = t[p + len - 1];
            int seg_next = t[p + len];
            long long gain = (long long)in.d(p_prev, seg_first) + in.d(seg_last, seg_next)
                             - in.d(p_prev, seg_next);
            evals += 3;
            if (gain <= 0) continue;

            // candidate insertion points: neighbours of the segment endpoints
            int best_q = -1, best_delta = INT32_MAX;
            bool best_rev = false;
            for (int which = 0; which < 2; ++which) {
                int anchor = which ? seg_last : seg_first;
                const int* nb = nl.list(anchor);
                for (int ii = 0; ii < k; ++ii) {
                    int c = nb[ii];
                    if (c == p_prev || c == seg_next) continue;
                    int pc = pos[c];
                    if (pc >= p && pc < p + len) continue;      // inside segment
                    int cc = t[(pc + 1) % n];
                    int pcc = pos[cc];
                    if (pcc >= p && pcc < p + len) continue;
                    int dccc = in.d(c, cc);
                    int fwd = in.d(c, seg_first) + in.d(seg_last, cc) - dccc;
                    int rev = in.d(c, seg_last) + in.d(seg_first, cc) - dccc;
                    evals += 5;
                    int delta = std::min(fwd, rev);
                    if (delta < best_delta) { best_delta = delta; best_q = pc; best_rev = rev < fwd; }
                }
            }
            if (best_q >= 0 && best_delta < gain) {
                // extract segment, insert after best_q
                std::vector<int> seg(t.begin() + p, t.begin() + p + len);
                int ci = best_q;
                t.erase(t.begin() + p, t.begin() + p + len);
                if (ci > p) ci -= len;
                if (best_rev) std::reverse(seg.begin(), seg.end());
                t.insert(t.begin() + ci + 1, seg.begin(), seg.end());
                int lo = std::min(p, ci + 1);
                int hi = std::max(p + len - 1, ci + len);
                if (hi > n - 1) hi = n - 1;
                for (int i = lo; i <= hi; ++i) pos[t[i]] = i;
                ++moves;
                any = true;
            }
        }
    }
    return any;
}

struct SearchStats {
    long long moves = 0;
    long long evals = 0;
    int rounds = 0;
};

// Alternate 2-opt and Or-opt until neither improves.
inline void local_search(const Instance& in, const NeighborLists& nl,
                         std::vector<int>& t, std::vector<int>& pos,
                         int maxseg, bool use_dlb, int max_rounds,
                         SearchStats& st) {
    for (int r = 0; r < max_rounds; ++r) {
        bool a = two_opt_pass(in, nl, t, pos, st.moves, st.evals, use_dlb);
        bool b = false;
        if (maxseg > 0) b = or_opt_pass(in, nl, t, pos, maxseg, st.moves, st.evals);
        st.rounds = r + 1;
        if (!a && !b) break;
    }
}

} // namespace tsp
