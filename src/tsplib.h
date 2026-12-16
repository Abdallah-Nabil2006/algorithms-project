// TSPLIB parser and distance functions, following the TSPLIB95 specification
// (Reinelt 1995) exactly.  Verified against the published optimal tour lengths
// by scripts/verify_optima.py.
#pragma once
#include <string>
#include <vector>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <sstream>
#include <algorithm>
#include <stdexcept>

namespace tsp {

enum class EWT { EUC_2D, CEIL_2D, ATT, GEO, EXPLICIT, UNKNOWN };

struct Instance {
    std::string name;
    std::string ewt_name;
    std::string fmt_name;
    int n = 0;
    EWT ewt = EWT::UNKNOWN;
    std::vector<double> x, y;   // coordinates (GEO: x=lat rad, y=lon rad)
    std::vector<int> mat;       // n*n, EXPLICIT only
    bool has_coords = false;

    inline int d(int i, int j) const {
        switch (ewt) {
        case EWT::EUC_2D: {
            double xd = x[i] - x[j], yd = y[i] - y[j];
            return (int)(std::sqrt(xd * xd + yd * yd) + 0.5);
        }
        case EWT::CEIL_2D: {
            double xd = x[i] - x[j], yd = y[i] - y[j];
            return (int)std::ceil(std::sqrt(xd * xd + yd * yd));
        }
        case EWT::ATT: {
            double xd = x[i] - x[j], yd = y[i] - y[j];
            double r = std::sqrt((xd * xd + yd * yd) / 10.0);
            int t = (int)(r + 0.5);
            return (t < r) ? t + 1 : t;
        }
        case EWT::GEO: {
            // TSPLIB uses PI = 3.141592 (truncated) and R = 6378.388.
            double q1 = std::cos(y[i] - y[j]);
            double q2 = std::cos(x[i] - x[j]);
            double q3 = std::cos(x[i] + x[j]);
            double arg = 0.5 * ((1.0 + q1) * q2 - (1.0 - q1) * q3);
            if (arg > 1.0) arg = 1.0;
            if (arg < -1.0) arg = -1.0;
            return (int)(6378.388 * std::acos(arg) + 1.0);
        }
        case EWT::EXPLICIT:
            return mat[(size_t)i * (size_t)n + (size_t)j];
        default:
            return 0;
        }
    }
};

inline std::string trim(const std::string& s) {
    size_t a = s.find_first_not_of(" \t\r\n");
    if (a == std::string::npos) return "";
    size_t b = s.find_last_not_of(" \t\r\n");
    return s.substr(a, b - a + 1);
}

inline std::string upper(std::string s) {
    for (auto& c : s) c = (char)toupper((unsigned char)c);
    return s;
}

inline double geo_rad(double v) {
    // TSPLIB GEO: v = deg.min  (e.g. 38.24 means 38 degrees 24 minutes)
    const double PI = 3.141592;
    int deg = (int)v;
    double min = v - deg;
    return PI * (deg + 5.0 * min / 3.0) / 180.0;
}

inline Instance load_tsplib(const std::string& path) {
    std::ifstream f(path);
    if (!f) throw std::runtime_error("cannot open " + path);
    std::vector<std::string> lines;
    std::string line;
    while (std::getline(f, line)) lines.push_back(line);

    Instance in;
    std::string ewt_s, fmt_s;
    size_t i = 0;
    std::string section;
    for (; i < lines.size(); ++i) {
        std::string L = trim(lines[i]);
        if (L.empty()) continue;
        std::string U = upper(L);
        if (U.find("NODE_COORD_SECTION") != std::string::npos) { section = "COORD"; ++i; break; }
        if (U.find("EDGE_WEIGHT_SECTION") != std::string::npos) { section = "EW"; ++i; break; }
        if (U.find("DISPLAY_DATA_SECTION") != std::string::npos) { section = "DISP"; ++i; break; }
        if (U.find("EOF") != std::string::npos) { break; }
        size_t c = L.find(':');
        if (c != std::string::npos) {
            std::string k = upper(trim(L.substr(0, c)));
            std::string v = trim(L.substr(c + 1));
            if (k == "NAME") in.name = v;
            else if (k == "DIMENSION") in.n = atoi(v.c_str());
            else if (k == "EDGE_WEIGHT_TYPE") ewt_s = upper(v);
            else if (k == "EDGE_WEIGHT_FORMAT") fmt_s = upper(v);
        }
    }
    in.ewt_name = ewt_s;
    in.fmt_name = fmt_s;

    // collect all remaining numeric tokens (stops at EOF / next section keyword)
    std::vector<double> nums;
    for (; i < lines.size(); ++i) {
        std::string L = trim(lines[i]);
        if (L.empty()) continue;
        std::string U = upper(L);
        if (U.find("EOF") != std::string::npos) break;
        if (U.find("DISPLAY_DATA_SECTION") != std::string::npos) break;
        if (U.find("_SECTION") != std::string::npos) break;
        std::istringstream ss(L);
        double v;
        while (ss >> v) nums.push_back(v);
    }

    if (ewt_s == "EUC_2D") in.ewt = EWT::EUC_2D;
    else if (ewt_s == "CEIL_2D") in.ewt = EWT::CEIL_2D;
    else if (ewt_s == "ATT") in.ewt = EWT::ATT;
    else if (ewt_s == "GEO") in.ewt = EWT::GEO;
    else if (ewt_s == "EXPLICIT") in.ewt = EWT::EXPLICIT;
    else in.ewt = EWT::UNKNOWN;

    if (section == "COORD" || in.ewt != EWT::EXPLICIT) {
        if (nums.size() < (size_t)in.n * 3) throw std::runtime_error("short NODE_COORD_SECTION in " + path);
        in.x.resize(in.n);
        in.y.resize(in.n);
        for (int k = 0; k < in.n; ++k) {
            double cx = nums[3 * k + 1], cy = nums[3 * k + 2];
            if (in.ewt == EWT::GEO) { cx = geo_rad(cx); cy = geo_rad(cy); }
            in.x[k] = cx;
            in.y[k] = cy;
        }
        in.has_coords = true;
    } else {
        in.mat.assign((size_t)in.n * (size_t)in.n, 0);
        const int n = in.n;
        auto setm = [&](int a, int b, int v) {
            in.mat[(size_t)a * n + b] = v;
            in.mat[(size_t)b * n + a] = v;
        };
        if (fmt_s == "FULL_MATRIX") {
            if (nums.size() < (size_t)n * n) throw std::runtime_error("short FULL_MATRIX in " + path);
            for (int a = 0; a < n; ++a)
                for (int b = 0; b < n; ++b) in.mat[(size_t)a * n + b] = (int)nums[(size_t)a * n + b];
        } else if (fmt_s == "UPPER_ROW" || fmt_s == "UPPER_COL") {
            size_t t = 0;
            for (int a = 0; a < n; ++a)
                for (int b = a + 1; b < n; ++b) setm(a, b, (int)nums[t++]);
        } else if (fmt_s == "LOWER_ROW" || fmt_s == "LOWER_COL") {
            size_t t = 0;
            for (int a = 0; a < n; ++a)
                for (int b = 0; b < a; ++b) setm(a, b, (int)nums[t++]);
        } else if (fmt_s == "UPPER_DIAG_ROW" || fmt_s == "UPPER_DIAG_COL") {
            size_t t = 0;
            for (int a = 0; a < n; ++a)
                for (int b = a; b < n; ++b) setm(a, b, (int)nums[t++]);
        } else if (fmt_s == "LOWER_DIAG_ROW" || fmt_s == "LOWER_DIAG_COL") {
            size_t t = 0;
            for (int a = 0; a < n; ++a)
                for (int b = 0; b <= a; ++b) setm(a, b, (int)nums[t++]);
        } else {
            throw std::runtime_error("unsupported EDGE_WEIGHT_FORMAT " + fmt_s + " in " + path);
        }
    }
    return in;
}

inline long long tour_cost(const Instance& in, const std::vector<int>& t) {
    long long s = 0;
    int n = (int)t.size();
    for (int i = 0; i < n; ++i) s += in.d(t[i], t[(i + 1) % n]);
    return s;
}

// Does the tour visit every city exactly once?
inline bool is_permutation(const std::vector<int>& t, int n) {
    if ((int)t.size() != n) return false;
    std::vector<char> seen(n, 0);
    for (int v : t) {
        if (v < 0 || v >= n || seen[v]) return false;
        seen[v] = 1;
    }
    return true;
}

} // namespace tsp
