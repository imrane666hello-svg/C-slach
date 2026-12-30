#pragma once
// C slash (C/) Native C++17 Standard Library — math/expressions
// Evaluates arithmetic & Unicode math expressions (π, ², ³, √) with implicit multiplication.

#include "csl_runtime.hpp"

#include <cctype>
#include <cmath>
#include <regex>
#include <string>
#include <unordered_map>
#include <vector>

namespace csl::math_expr {

constexpr double kPi = 3.14159265358979323846;
constexpr double kE  = 2.71828182845904523536;

inline bool is_builtin_fn(const std::string& name) {
    return name == "sqrt" || name == "sin" || name == "cos" || name == "tan" ||
           name == "exp" || name == "ln" || name == "log" || name == "abs";
}

inline double call_builtin_fn(const std::string& name, double x) {
    if (name == "sqrt") return std::sqrt(x);
    if (name == "sin") return std::sin(x);
    if (name == "cos") return std::cos(x);
    if (name == "tan") return std::tan(x);
    if (name == "exp") return std::exp(x);
    if (name == "ln") return std::log(x);
    if (name == "log") return std::log10(x);
    if (name == "abs") return std::fabs(x);
    throw CSLError("NameErr", "Unknown math function '" + name + "'");
}

inline CSLValue eval_math_expr(
    const std::string& raw,
    const std::unordered_map<std::string, CSLValue>& env
) {
    // Substitute var(name) with numeric value
    std::string s;
    for (size_t i = 0; i < raw.size();) {
        if (raw.compare(i, 4, "var(") == 0 && (i == 0 || (!std::isalnum(static_cast<unsigned char>(raw[i - 1])) && raw[i - 1] != '_'))) {
            size_t j = i + 4;
            while (j < raw.size() && std::isspace(static_cast<unsigned char>(raw[j]))) ++j;
            size_t start = j;
            while (j < raw.size() && (std::isalnum(static_cast<unsigned char>(raw[j])) || raw[j] == '_')) ++j;
            std::string name = raw.substr(start, j - start);
            while (j < raw.size() && std::isspace(static_cast<unsigned char>(raw[j]))) ++j;
            if (j < raw.size() && raw[j] == ')') {
                CSLValue v = env_get(env, name);
                if (v.is_null()) throw CSLError("NullErr", "Variable '" + name + "' is NULL and cannot be used in math");
                if (v.is_undefined()) throw CSLError("UndefinedErr", "Variable '" + name + "' is undefined and cannot be used in math");
                std::ostringstream oss;
                oss << std::setprecision(15) << v.to_double();
                s += oss.str();
                i = j + 1;
                continue;
            }
        }
        s.push_back(raw[i++]);
    }

    struct MTok {
        enum Kind { NUM, IDENT, LPAREN, RPAREN, OP, END } kind;
        std::string text;
        double num = 0.0;
    };

    std::vector<MTok> toks;
    auto prev_is_val = [&]() -> bool {
        if (toks.empty()) return false;
        auto k = toks.back().kind;
        return k == MTok::NUM || k == MTok::IDENT || k == MTok::RPAREN;
    };
    auto push_tok = [&](MTok::Kind k, const std::string& text, double num = 0.0) {
        if (k == MTok::NUM || k == MTok::IDENT || k == MTok::LPAREN) {
            if (prev_is_val()) {
                bool is_fn = (k == MTok::LPAREN && toks.back().kind == MTok::IDENT && is_builtin_fn(toks.back().text));
                if (!is_fn) toks.push_back({MTok::OP, "*", 0.0});
            }
        }
        toks.push_back({k, text, num});
    };

    auto has_env_var = [&](const std::string& w) {
        return env.find(w) != env.end() || global_env().find(w) != global_env().end();
    };

    for (size_t i = 0; i < s.size();) {
        unsigned char c = static_cast<unsigned char>(s[i]);
        if (std::isspace(c)) {
            ++i;
            continue;
        }
        // UTF-8 π = CF 80
        if (c == 0xCF && i + 1 < s.size() && static_cast<unsigned char>(s[i + 1]) == 0x80) {
            push_tok(MTok::NUM, "pi", kPi);
            i += 2;
            continue;
        }
        // UTF-8 ² = C2 B2
        if (c == 0xC2 && i + 1 < s.size() && static_cast<unsigned char>(s[i + 1]) == 0xB2) {
            toks.push_back({MTok::OP, "^", 0.0});
            toks.push_back({MTok::NUM, "2", 2.0});
            i += 2;
            continue;
        }
        // UTF-8 ³ = C2 B3
        if (c == 0xC2 && i + 1 < s.size() && static_cast<unsigned char>(s[i + 1]) == 0xB3) {
            toks.push_back({MTok::OP, "^", 0.0});
            toks.push_back({MTok::NUM, "3", 3.0});
            i += 2;
            continue;
        }
        // UTF-8 √ = E2 88 9A
        if (c == 0xE2 && i + 2 < s.size() &&
            static_cast<unsigned char>(s[i + 1]) == 0x88 &&
            static_cast<unsigned char>(s[i + 2]) == 0x9A) {
            push_tok(MTok::IDENT, "sqrt");
            i += 3;
            continue;
        }
        if (std::isdigit(c) || c == '.') {
            size_t start = i;
            while (i < s.size() && (std::isdigit(static_cast<unsigned char>(s[i])) || s[i] == '.')) ++i;
            std::string num_s = s.substr(start, i - start);
            push_tok(MTok::NUM, num_s, std::stod(num_s));
            continue;
        }
        if (std::isalpha(c) || c == '_') {
            size_t start = i;
            while (i < s.size() && (std::isalnum(static_cast<unsigned char>(s[i])) || s[i] == '_')) ++i;
            std::string word = s.substr(start, i - start);
            if (!is_builtin_fn(word) && !has_env_var(word) && word != "pi" && word != "e" && word.size() > 1) {
                for (char ch : word) {
                    push_tok(MTok::IDENT, std::string(1, ch));
                }
            } else {
                push_tok(MTok::IDENT, word);
            }
            continue;
        }
        if (c == '(') { push_tok(MTok::LPAREN, "("); ++i; continue; }
        if (c == ')') { toks.push_back({MTok::RPAREN, ")", 0.0}); ++i; continue; }
        if (c == '+' || c == '-' || c == '*' || c == '/' || c == '^') {
            toks.push_back({MTok::OP, std::string(1, static_cast<char>(c)), 0.0});
            ++i;
            continue;
        }
        throw CSLError("SyntaxErr", std::string("Unexpected character '") + s[i] + "' in math expression");
    }

    size_t pos = 0;
    auto peek = [&]() -> MTok { return pos < toks.size() ? toks[pos] : MTok{MTok::END, "", 0.0}; };
    auto adv = [&]() -> MTok { return toks[pos++]; };

    std::function<double()> parse_add, parse_mul, parse_pow, parse_unary, parse_primary;

    parse_add = [&]() -> double {
        double v = parse_mul();
        while (peek().kind == MTok::OP && (peek().text == "+" || peek().text == "-")) {
            std::string op = adv().text;
            double r = parse_mul();
            v = (op == "+") ? (v + r) : (v - r);
        }
        return v;
    };

    parse_mul = [&]() -> double {
        double v = parse_pow();
        while (peek().kind == MTok::OP && (peek().text == "*" || peek().text == "/")) {
            std::string op = adv().text;
            double r = parse_pow();
            if (op == "/") {
                if (r == 0.0) throw CSLError("DivisionByZeroErr", "cannot divide by zero");
                v /= r;
            } else {
                v *= r;
            }
        }
        return v;
    };

    parse_pow = [&]() -> double {
        double base = parse_unary();
        if (peek().kind == MTok::OP && peek().text == "^") {
            adv();
            return std::pow(base, parse_pow());
        }
        return base;
    };

    parse_unary = [&]() -> double {
        if (peek().kind == MTok::OP && peek().text == "-") { adv(); return -parse_unary(); }
        if (peek().kind == MTok::OP && peek().text == "+") { adv(); return parse_unary(); }
        return parse_primary();
    };

    parse_primary = [&]() -> double {
        MTok t = peek();
        if (t.kind == MTok::NUM) { adv(); return t.num; }
        if (t.kind == MTok::LPAREN) {
            adv();
            double v = parse_add();
            if (peek().kind != MTok::RPAREN) throw CSLError("SyntaxErr", "Missing ')' in math expression");
            adv();
            return v;
        }
        if (t.kind == MTok::IDENT) {
            adv();
            if (is_builtin_fn(t.text) && peek().kind == MTok::LPAREN) {
                adv();
                double arg = parse_add();
                if (peek().kind != MTok::RPAREN) throw CSLError("SyntaxErr", "Missing ')' after " + t.text);
                adv();
                return call_builtin_fn(t.text, arg);
            }
            if (t.text == "pi") return kPi;
            if (t.text == "e") return kE;
            CSLValue ev = env_get(env, t.text);
            if (ev.is_null()) throw CSLError("NullErr", "Variable '" + t.text + "' is NULL");
            if (ev.is_undefined()) throw CSLError("UndefinedErr", "Variable '" + t.text + "' is undefined");
            return ev.to_double();
        }
        throw CSLError("SyntaxErr", "Unexpected token '" + t.text + "' in math expression");
    };

    double res = parse_add();
    if (pos < toks.size()) throw CSLError("SyntaxErr", "Unexpected trailing token '" + toks[pos].text + "'");
    if (std::fabs(res - std::round(res)) < 1e-12) {
        return CSLValue(static_cast<int64_t>(std::llround(res)));
    }
    return CSLValue(std::round(res * 1e10) / 1e10);
}

} // namespace csl::math_expr
