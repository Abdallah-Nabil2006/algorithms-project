// tspbench: benchmark driver for TSP heuristics.
//
//   tspbench cost --instance F --tour T
//   tspbench run  --instance F --algo ALGO [options]
//
// ALGO: nn | christofides | 2opt | oropt | 2optoropt
// Options: --starts N  --k K  --seg M  --nodlb  --reps R  --seed S  --tour-out F
//
// Output: one CSV line per repetition on stdout:
//   instance,n,ewt,algo,params,rep,cost,time_ms,moves,evals,rounds,valid
#include "tsplib.h"
#include "local_search.h"
#include "christofides.h"
#include <chrono>
#include <cstring>
#include <climits>
#include <iostream>
#include <string>

using namespace tsp;

static double now_ms() {
    using namespace std::chrono;
    return duration<double, std::milli>(steady_clock::now().time_since_epoch()).count();
}

static std::string argval(int argc, char** argv, const std::string& name, const std::string& def = "") {
    for (int i = 1; i + 1 < argc; ++i)
        if (name == argv[i]) return argv[i + 1];
    return def;
}
static bool flag(int argc, char** argv, const std::string& name) {
    for (int i = 1; i < argc; ++i)
        if (name == argv[i]) return true;
    return false;
}

int main(int argc, char** argv) {
    if (argc < 2) {
        std::fprintf(stderr, "usage: tspbench cost|run ...\n");
        return 2;
    }
    std::string mode = argv[1];
    std::string inst_path = argval(argc, argv, "--instance");
    if (inst_path.empty()) { std::fprintf(stderr, "missing --instance\n"); return 2; }
    Instance in = load_tsplib(inst_path);

    if (mode == "convert") {
        // write a FULL_MATRIX TSPLIB file (LKH only reads FULL_MATRIX for EXPLICIT)
        std::string out = argval(argc, argv, "--out");
        FILE* f = std::fopen(out.c_str(), "w");
        if (!f) { std::fprintf(stderr, "cannot write %s\n", out.c_str()); return 2; }
        std::fprintf(f, "NAME: %s\nTYPE: TSP\nDIMENSION: %d\nEDGE_WEIGHT_TYPE: EXPLICIT\n"
                        "EDGE_WEIGHT_FORMAT: FULL_MATRIX\nEDGE_WEIGHT_SECTION\n", in.name.c_str(), in.n);
        for (int a = 0; a < in.n; ++a) {
            for (int b = 0; b < in.n; ++b) std::fprintf(f, "%d ", in.d(a, b));
            std::fprintf(f, "\n");
        }
        std::fprintf(f, "EOF\n");
        std::fclose(f);
        return 0;
    }

    if (mode == "cost") {
        std::string tour_path = argval(argc, argv, "--tour");
        std::ifstream f(tour_path);
        if (!f) { std::fprintf(stderr, "cannot open tour\n"); return 2; }
        std::vector<int> t;
        int v;
        while (f >> v) t.push_back(v - 1);       // TSPLIB tours are 1-based
        if (!is_permutation(t, in.n)) { std::fprintf(stderr, "tour is not a permutation of 1..n\n"); return 3; }
        std::printf("%lld\n", tour_cost(in, t));
        return 0;
    }

    // ---- run mode
    std::string algo = argval(argc, argv, "--algo");
    int starts = atoi(argval(argc, argv, "--starts", "1").c_str());
    int k = atoi(argval(argc, argv, "--k", "10").c_str());
    int seg = atoi(argval(argc, argv, "--seg", "3").c_str());
    int reps = atoi(argval(argc, argv, "--reps", "1").c_str());
    unsigned long long seed = strtoull(argval(argc, argv, "--seed", "12345").c_str(), nullptr, 10);
    bool use_dlb = !flag(argc, argv, "--nodlb");
    std::string tour_out = argval(argc, argv, "--tour-out");

    NeighborLists nl;
    if (algo == "2opt" || algo == "oropt" || algo == "2optoropt") nl = build_knn(in, k);

    char params[256];
    std::snprintf(params, sizeof(params), "k=%d;starts=%d;seg=%d;dlb=%d", k, starts, seg, (int)use_dlb);

    for (int rep = 0; rep < reps; ++rep) {
        std::mt19937_64 rng(seed + 1000003ULL * (unsigned long long)rep);
        long long best_cost = LLONG_MAX;
        std::vector<int> best_tour;
        SearchStats total;
        double t0 = now_ms();

        if (algo == "christofides") {
#ifdef HAVE_LEMON
            std::vector<int> t = christofides(in);
            best_cost = tour_cost(in, t);
            best_tour = t;
#else
            std::fprintf(stderr, "built without LEMON\n");
            return 4;
#endif
        } else if (algo == "nn") {
            int start = (int)(rng() % in.n);
            std::vector<int> t = nearest_neighbour(in, start);
            best_cost = tour_cost(in, t);
            best_tour = t;
        } else {
            for (int s = 0; s < starts; ++s) {
                int start = (int)(rng() % in.n);
                std::vector<int> t = nearest_neighbour(in, start);
                std::vector<int> pos(in.n);
                set_positions(t, pos);
                if (algo == "2opt") {
                    two_opt_pass(in, nl, t, pos, total.moves, total.evals, use_dlb);
                } else if (algo == "oropt") {
                    or_opt_pass(in, nl, t, pos, seg, total.moves, total.evals);
                } else {
                    local_search(in, nl, t, pos, seg, use_dlb, 50, total);
                }
                long long c = tour_cost(in, t);
                if (c < best_cost) { best_cost = c; best_tour = t; }
            }
        }
        double dt = now_ms() - t0;

        int valid = is_permutation(best_tour, in.n) ? 1 : 0;
        long long recheck = valid ? tour_cost(in, best_tour) : -1;
        if (valid && recheck != best_cost) { std::fprintf(stderr, "cost mismatch!\n"); return 5; }

        std::printf("%s,%d,%s,%s,%s,%d,%lld,%.4f,%lld,%lld,%d,%d\n",
                    in.name.c_str(), in.n, in.ewt_name.c_str(), algo.c_str(), params, rep,
                    best_cost, dt, total.moves, total.evals, total.rounds, valid);

        if (!tour_out.empty() && rep == reps - 1) {
            FILE* f = std::fopen(tour_out.c_str(), "w");
            for (int v : best_tour) std::fprintf(f, "%d\n", v + 1);
            std::fclose(f);
        }
    }
    return 0;
}
