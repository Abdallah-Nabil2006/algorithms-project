// lkh_solve: thin command-line wrapper around LKH-3.0.8 (Helsgaun), used as the
// strong baseline.  LKH is compiled from the LKH-3.0.8 sources (via the elkai
// packaging, which exposes ElkaiSolveProblem() instead of a CLI main()).
//
// usage: lkh_solve problem.tsp runs max_trials time_limit seed tour.out
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include "gb_string.h"

void ElkaiSolveProblem(gbString params, gbString problem, int *tourSize, int **tourPtr);

static char* read_file(const char* path) {
    FILE* f = fopen(path, "rb");
    if (!f) { perror("open problem"); exit(2); }
    fseek(f, 0, SEEK_END);
    long n = ftell(f);
    fseek(f, 0, SEEK_SET);
    char* buf = (char*)malloc((size_t)n + 1);
    size_t got = fread(buf, 1, (size_t)n, f);
    buf[got] = 0;
    fclose(f);
    return buf;
}

int main(int argc, char** argv) {
    if (argc < 7) {
        fprintf(stderr, "usage: lkh_solve problem.tsp runs max_trials time_limit seed tour.out\n");
        return 2;
    }
    char* prob = read_file(argv[1]);
    int runs = atoi(argv[2]);
    long max_trials = atol(argv[3]);
    double time_limit = atof(argv[4]);
    int seed = atoi(argv[5]);
    const char* tour_out = argv[6];

    char params[1024];
    snprintf(params, sizeof(params),
             "PROBLEM_FILE = :stdin:\n"
             "RUNS = %d\n"
             "MAX_TRIALS = %ld\n"
             "TIME_LIMIT = %.3f\n"
             "SEED = %d\n"
             "TRACE_LEVEL = 0\n",
             runs, max_trials, time_limit, seed);

    gbString gp = gb_make_string(params);
    gbString gpr = gb_make_string(prob);
    int size = 0;
    int* tour = NULL;
    clock_t c0 = clock();
    ElkaiSolveProblem(gp, gpr, &size, &tour);
    double el = (double)(clock() - c0) / CLOCKS_PER_SEC;

    FILE* f = fopen(tour_out, "w");
    if (!f) { perror("tour out"); return 3; }
    for (int i = 0; i < size; ++i) fprintf(f, "%d\n", tour[i]);
    fclose(f);
    fprintf(stderr, "lkh_seconds %.4f size %d\n", el, size);
    gb_free_string(gp);
    gb_free_string(gpr);
    free(prob);
    return 0;
}
