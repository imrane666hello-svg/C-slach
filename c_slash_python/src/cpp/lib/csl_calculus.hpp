#pragma once
// C slash (C/) Native C++17 Standard Library — math/calculus
// Symbolic derivatives, indefinite/definite integrals, eq(), qeq(), peq()

#include "csl_math.hpp"
#include "csl_runtime.hpp"

#include <algorithm>
#include <cctype>
#include <cmath>
#include <complex>
#include <map>
#include <sstream>
#include <string>
#include <utility>
#include <vector>

namespace csl::calculus {

inline std::string fmt_num(double n, double tol = 1e-7) {
    if (std::fabs(n) < tol) return "0";
    if (std::fabs(n - std::round(n)) < tol) {
        return std::to_string(static_cast<int64_t>(std::llround(n)));
    }
    std::ostringstream oss;
    oss << std::setprecision(6) << n;
    return oss.str();
}

inline std::string fmt_complex(const std::complex<double>& z, double tol = 1e-6) {
    if (std::fabs(z.imag()) < tol) return fmt_num(z.real(), tol);
    if (std::fabs(z.real()) < tol) return fmt_num(z.imag(), tol) + "i";
    std::string sign = z.imag() >= 0 ? "+" : "-";
    return fmt_num(z.real(), tol) + " " + sign + " " + fmt_num(std::fabs(z.imag()), tol) + "i";
}

inline std::string fmt_fraction_or_float(double c) {
    if (std::fabs(c - std::round(c)) < 1e-9) {
        return std::to_string(static_cast<int64_t>(std::llround(c)));
    }
    int best_n = 0, best_d = 1;
    double best_err = 1e9;
    for (int d = 1; d <= 100; ++d) {
        int n = static_cast<int>(std::llround(c * d));
        double err = std::fabs(static_cast<double>(n) / d - c);
        if (err < best_err) {
            best_err = err;
            best_n = n;
            best_d = d;
        }
    }
    if (best_err < 1e-9) {
        return "(" + std::to_string(best_n) + "/" + std::to_string(best_d) + ")";
    }
    return fmt_num(c);
}

inline std::string normalize_sup(const std::string& s) {
    std::string out;
    for (size_t i = 0; i < s.size();) {
        unsigned char c0 = static_cast<unsigned char>(s[i]);
        if (c0 == 0xC2 && i + 1 < s.size()) {
            unsigned char c1 = static_cast<unsigned char>(s[i + 1]);
            if (c1 == 0xB2) { out += "^2"; i += 2; continue; }
            if (c1 == 0xB3) { out += "^3"; i += 2; continue; }
            if (c1 == 0xB9) { out += "^1"; i += 2; continue; }
        }
        if (c0 == 0xE2 && i + 2 < s.size() && static_cast<unsigned char>(s[i + 1]) == 0x81) {
            unsigned char c2 = static_cast<unsigned char>(s[i + 2]);
            if (c2 == 0xB0) { out += "^0"; i += 3; continue; }
            if (c2 >= 0xB4 && c2 <= 0xB9) {
                out += "^";
                out.push_back(static_cast<char>('4' + (c2 - 0xB4)));
                i += 3;
                continue;
            }
        }
        out.push_back(s[i++]);
    }
    return out;
}

inline std::string sup_for_pow(int p) {
    static const char* map[] = {"", "", "\xC2\xB2", "\xC2\xB3", "\xE2\x81\xB4", "\xE2\x81\xB5", "\xE2\x81\xB6", "\xE2\x81\xB7", "\xE2\x81\xB8", "\xE2\x81\xB9"};
    if (p >= 2 && p <= 9) return map[p];
    return "^" + std::to_string(p);
}

inline char detect_var(const std::string& expr) {
    for (char c : expr) {
        if (std::isalpha(static_cast<unsigned char>(c))) return c;
    }
    return 'x';
}

inline std::map<int, double> parse_poly(const std::string& expr, char var) {
    std::string norm = normalize_sup(expr);
    std::string s;
    for (char c : norm) {
        if (!std::isspace(static_cast<unsigned char>(c))) s.push_back(c);
    }
    std::map<int, double> terms;
    if (s.empty()) return terms;
    if (s[0] != '+' && s[0] != '-') s = "+" + s;

    size_t i = 0;
    while (i < s.size()) {
        double sign = (s[i] == '-') ? -1.0 : 1.0;
        ++i;
        size_t start = i;
        while (i < s.size() && s[i] != '+' && s[i] != '-') ++i;
        std::string body = s.substr(start, i - start);
        if (body.empty()) continue;

        size_t vp = body.find(var);
        double coeff = 0.0;
        int power = 0;
        if (vp != std::string::npos) {
            std::string cs = body.substr(0, vp);
            if (!cs.empty() && cs.back() == '*') cs.pop_back();
            coeff = sign * (cs.empty() ? 1.0 : std::stod(cs));
            std::string es = body.substr(vp + 1);
            if (es.empty()) power = 1;
            else if (es[0] == '^') power = std::stoi(es.substr(1));
            else throw CSLError("SyntaxErr", "Unsupported polynomial term: '" + body + "'");
        } else {
            coeff = sign * std::stod(body);
            power = 0;
        }
        terms[power] += coeff;
    }
    return terms;
}

inline std::string format_poly(const std::map<int, double>& terms, char var, bool use_fractions = false) {
    std::vector<std::pair<int, double>> nz;
    for (auto it = terms.rbegin(); it != terms.rend(); ++it) {
        if (std::fabs(it->second) > 1e-12) nz.push_back(*it);
    }
    if (nz.empty()) return "0";
    std::string out;
    for (size_t idx = 0; idx < nz.size(); ++idx) {
        int p = nz[idx].first;
        double c = nz[idx].second;
        double ac = std::fabs(c);
        if (idx == 0) out += (c < 0 ? "-" : "");
        else out += (c < 0 ? " - " : " + ");
        if (p == 0) {
            out += use_fractions ? fmt_fraction_or_float(ac) : fmt_num(ac);
        } else {
            std::string cs;
            if (std::fabs(ac - 1.0) >= 1e-12) {
                cs = use_fractions ? fmt_fraction_or_float(ac) : fmt_num(ac);
            }
            if (p == 1) out += cs + var;
            else out += cs + var + sup_for_pow(p);
        }
    }
    return out;
}

inline double eval_poly(const std::map<int, double>& terms, double x) {
    double total = 0.0;
    for (const auto& kv : terms) total += kv.second * std::pow(x, kv.first);
    return total;
}

inline CSLValue first_der(const std::string& expr) {
    char var = detect_var(expr);
    auto terms = parse_poly(expr, var);
    std::map<int, double> d;
    for (const auto& kv : terms) {
        if (kv.first > 0) d[kv.first - 1] += kv.second * kv.first;
    }
    return CSLValue(format_poly(d, var));
}

inline CSLValue integral(const std::string& raw) {
    std::vector<std::string> parts;
    std::stringstream ss(raw);
    std::string seg;
    while (std::getline(ss, seg, ',')) {
        size_t a = seg.find_first_not_of(" \t\r\n");
        size_t b = seg.find_last_not_of(" \t\r\n");
        parts.push_back(a == std::string::npos ? "" : seg.substr(a, b - a + 1));
    }
    if (parts.empty()) throw CSLError("SyntaxErr", "integral() requires an expression");
    char var = detect_var(parts[0]);
    auto terms = parse_poly(parts[0], var);
    std::map<int, double> anti;
    for (const auto& kv : terms) {
        anti[kv.first + 1] += kv.second / (kv.first + 1);
    }
    if (parts.size() == 1) {
        std::string body = format_poly(anti, var, true);
        return CSLValue(body == "0" ? std::string("C") : (body + " + C"));
    }
    if (parts.size() == 3) {
        std::unordered_map<std::string, CSLValue> empty_env;
        double lo = math_expr::eval_math_expr(parts[1], empty_env).to_double();
        double hi = math_expr::eval_math_expr(parts[2], empty_env).to_double();
        double val = eval_poly(anti, hi) - eval_poly(anti, lo);
        if (std::fabs(val - std::round(val)) < 1e-9) {
            return CSLValue(static_cast<int64_t>(std::llround(val)));
        }
        return CSLValue(std::round(val * 1e6) / 1e6);
    }
    throw CSLError("SyntaxErr", "integral() expects 1 or 3 arguments");
}

inline std::pair<char, std::map<int, double>> equation_to_poly(const std::string& eq_s) {
    std::string lhs_s = eq_s, rhs_s = "0";
    size_t pos = eq_s.find('=');
    if (pos != std::string::npos) {
        lhs_s = eq_s.substr(0, pos);
        rhs_s = eq_s.substr(pos + 1);
    }
    char var = detect_var(lhs_s + rhs_s);
    auto lhs = parse_poly(lhs_s, var);
    auto rhs = parse_poly(rhs_s, var);
    for (const auto& kv : rhs) lhs[kv.first] -= kv.second;
    std::map<int, double> cleaned;
    for (const auto& kv : lhs) {
        if (std::fabs(kv.second) > 1e-12) cleaned[kv.first] = kv.second;
    }
    return {var, cleaned};
}

inline CSLValue peq(const std::string& equation);

inline CSLValue eq(const std::string& equation) {
    auto [var, terms] = equation_to_poly(equation);
    int deg = terms.empty() ? 0 : terms.rbegin()->first;
    if (deg > 1) return peq(equation);
    double a = terms.count(1) ? terms[1] : 0.0;
    double b = terms.count(0) ? terms[0] : 0.0;
    if (std::fabs(a) < 1e-12) {
        return CSLValue(std::fabs(b) < 1e-12 ? std::string("infinite solutions") : std::string("no solution"));
    }
    return CSLValue(std::string(1, var) + " = " + fmt_num(-b / a));
}

inline CSLValue qeq(const std::string& equation) {
    auto [var, terms] = equation_to_poly(equation);
    double a = terms.count(2) ? terms[2] : 0.0;
    double b = terms.count(1) ? terms[1] : 0.0;
    double c = terms.count(0) ? terms[0] : 0.0;
    if (std::fabs(a) < 1e-12) return eq(equation);
    double disc = b * b - 4.0 * a * c;
    std::string vs(1, var);
    if (disc > 1e-12) {
        double sd = std::sqrt(disc);
        double r1 = (-b + sd) / (2.0 * a);
        double r2 = (-b - sd) / (2.0 * a);
        return CSLValue(vs + "1 = " + fmt_num(r1) + ", " + vs + "2 = " + fmt_num(r2));
    }
    if (std::fabs(disc) <= 1e-12) {
        return CSLValue(vs + " = " + fmt_num(-b / (2.0 * a)));
    }
    double re = -b / (2.0 * a);
    double im = std::sqrt(-disc) / (2.0 * a);
    return CSLValue(vs + "1 = " + fmt_complex({re, im}) + ", " + vs + "2 = " + fmt_complex({re, -im}));
}

inline std::vector<std::complex<double>> durand_kerner(const std::vector<double>& coeffs_desc) {
    int deg = static_cast<int>(coeffs_desc.size()) - 1;
    if (deg <= 0) return {};
    double lead = coeffs_desc[0];
    std::vector<double> norm(coeffs_desc.size());
    for (size_t i = 0; i < coeffs_desc.size(); ++i) norm[i] = coeffs_desc[i] / lead;

    auto pval = [&](std::complex<double> z) {
        std::complex<double> acc(norm[0], 0.0);
        for (size_t i = 1; i < norm.size(); ++i) acc = acc * z + norm[i];
        return acc;
    };

    double max_c = 0.0;
    for (size_t i = 1; i < norm.size(); ++i) max_c = std::max(max_c, std::fabs(norm[i]));
    double radius = 1.0 + max_c;

    std::vector<std::complex<double>> roots(deg);
    for (int k = 0; k < deg; ++k) {
        double angle = 2.0 * math_expr::kPi * k / deg + 0.1234;
        roots[k] = radius * std::complex<double>(std::cos(angle), std::sin(angle));
    }

    for (int it = 0; it < 500; ++it) {
        double max_delta = 0.0;
        std::vector<std::complex<double>> next = roots;
        for (int i = 0; i < deg; ++i) {
            std::complex<double> denom(1.0, 0.0);
            for (int j = 0; j < deg; ++j) {
                if (i == j) continue;
                auto diff = roots[i] - roots[j];
                denom *= (std::abs(diff) > 1e-14) ? diff : std::complex<double>(1e-14, 0.0);
            }
            auto delta = pval(roots[i]) / denom;
            next[i] = roots[i] - delta;
            max_delta = std::max(max_delta, std::abs(delta));
        }
        roots = std::move(next);
        if (max_delta < 1e-10) break;
    }
    return roots;
}

inline CSLValue peq(const std::string& equation) {
    auto [var, terms] = equation_to_poly(equation);
    if (terms.empty()) return CSLValue(std::string("infinite solutions"));
    int deg = terms.rbegin()->first;
    if (deg == 0) return CSLValue(std::string("no solution"));
    if (deg == 1) return eq(equation);
    if (deg == 2) return qeq(equation);

    std::vector<double> desc;
    for (int p = deg; p >= 0; --p) {
        desc.push_back(terms.count(p) ? terms[p] : 0.0);
    }
    auto roots = durand_kerner(desc);
    std::sort(roots.begin(), roots.end(), [](const std::complex<double>& a, const std::complex<double>& b) {
        bool ac = std::fabs(a.imag()) > 1e-6;
        bool bc = std::fabs(b.imag()) > 1e-6;
        if (ac != bc) return !ac;
        if (std::fabs(a.real() - b.real()) > 1e-6) return a.real() < b.real();
        return a.imag() < b.imag();
    });
    std::string vs(1, var);
    std::string out;
    for (size_t i = 0; i < roots.size(); ++i) {
        if (i) out += ", ";
        out += vs + std::to_string(i + 1) + " = " + fmt_complex(roots[i]);
    }
    return CSLValue(out);
}

} // namespace csl::calculus
