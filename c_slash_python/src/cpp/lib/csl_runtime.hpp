#pragma once
// C slash (C/) Native C++17 Standard Library — Core Runtime
// Types: NULL, undefined, int, double, str, bool, bin, hex, rgb, hsv, List, Struct, Class Instance

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <functional>
#include <iomanip>
#include <iostream>
#include <memory>
#include <sstream>
#include <stdexcept>
#include <string>
#include <unordered_map>
#include <variant>
#include <vector>

namespace csl {

struct CSLError : public std::runtime_error {
    std::string err_type;
    CSLError(std::string type, const std::string& msg)
        : std::runtime_error(msg), err_type(std::move(type)) {}
};

struct CSLNullTag {};
struct CSLUndefinedTag {};

struct Bin {
    int64_t value = 0;
    explicit Bin(int64_t v = 0) : value(v) {}
    explicit Bin(const std::string& s) {
        std::string t = s;
        if (t.size() >= 2 && t[0] == '0' && (t[1] == 'b' || t[1] == 'B')) {
            t = t.substr(2);
        }
        value = std::stoll(t, nullptr, 2);
    }
    std::string to_string() const {
        if (value == 0) return "0b0";
        bool neg = value < 0;
        uint64_t u = neg ? static_cast<uint64_t>(-value) : static_cast<uint64_t>(value);
        std::string bits;
        while (u > 0) {
            bits.push_back((u & 1) ? '1' : '0');
            u >>= 1;
        }
        std::reverse(bits.begin(), bits.end());
        return neg ? ("-0b" + bits) : ("0b" + bits);
    }
    bool operator==(const Bin& o) const { return value == o.value; }
};

struct Hex {
    int64_t value = 0;
    explicit Hex(int64_t v = 0) : value(v) {}
    explicit Hex(const std::string& s) {
        value = std::stoll(s, nullptr, 16);
    }
    std::string to_string() const {
        std::ostringstream oss;
        if (value < 0) {
            oss << "-0x" << std::uppercase << std::hex << (-value);
        } else {
            oss << "0x" << std::uppercase << std::hex << value;
        }
        return oss.str();
    }
    bool operator==(const Hex& o) const { return value == o.value; }
};

struct HSV;

struct RGB {
    int r = 0, g = 0, b = 0;
    RGB(double rv = 0, double gv = 0, double bv = 0)
        : r(std::max(0, std::min(255, static_cast<int>(rv)))),
          g(std::max(0, std::min(255, static_cast<int>(gv)))),
          b(std::max(0, std::min(255, static_cast<int>(bv)))) {}

    std::string to_hex() const {
        std::ostringstream oss;
        oss << "#" << std::uppercase << std::hex << std::setfill('0')
            << std::setw(2) << r
            << std::setw(2) << g
            << std::setw(2) << b;
        return oss.str();
    }

    HSV to_hsv() const;

    std::string to_string() const {
        return "rgb(" + std::to_string(r) + ", " + std::to_string(g) + ", " + std::to_string(b) + ")";
    }

    bool operator==(const RGB& o) const { return r == o.r && g == o.g && b == o.b; }
};

struct HSV {
    double h = 0, s = 0, v = 0;
    HSV(double hv = 0, double sv = 0, double vv = 0) : h(hv), s(sv), v(vv) {}

    RGB to_rgb() const {
        double c = v * s;
        double hh = std::fmod(h, 360.0);
        if (hh < 0) hh += 360.0;
        hh /= 60.0;
        double x = c * (1.0 - std::fabs(std::fmod(hh, 2.0) - 1.0));
        double r1 = 0, g1 = 0, b1 = 0;
        if (hh < 1) { r1 = c; g1 = x; }
        else if (hh < 2) { r1 = x; g1 = c; }
        else if (hh < 3) { g1 = c; b1 = x; }
        else if (hh < 4) { g1 = x; b1 = c; }
        else if (hh < 5) { r1 = x; b1 = c; }
        else { r1 = c; b1 = x; }
        double m = v - c;
        return RGB(std::round((r1 + m) * 255.0), std::round((g1 + m) * 255.0), std::round((b1 + m) * 255.0));
    }

    std::string to_string() const {
        std::ostringstream oss;
        oss << std::fixed << std::setprecision(1)
            << "hsv(" << h << ", " << (s * 100.0) << "%, " << (v * 100.0) << "%)";
        return oss.str();
    }

    bool operator==(const HSV& o) const {
        return std::fabs(h - o.h) < 1e-9 && std::fabs(s - o.s) < 1e-9 && std::fabs(v - o.v) < 1e-9;
    }
};

inline HSV RGB::to_hsv() const {
    double r1 = r / 255.0, g1 = g / 255.0, b1 = b / 255.0;
    double cmax = std::max({r1, g1, b1});
    double cmin = std::min({r1, g1, b1});
    double delta = cmax - cmin;
    double h = 0.0;
    if (delta >= 1e-9) {
        if (cmax == r1) {
            double m = std::fmod((g1 - b1) / delta, 6.0);
            if (m < 0) m += 6.0;
            h = 60.0 * m;
        } else if (cmax == g1) {
            h = 60.0 * (((b1 - r1) / delta) + 2.0);
        } else {
            h = 60.0 * (((r1 - g1) / delta) + 4.0);
        }
    }
    double s = (cmax < 1e-9) ? 0.0 : (delta / cmax);
    return HSV(h, s, cmax);
}

struct CSLValue;
struct StructEntry;
struct CSLList;
struct CSLStruct;
struct CSLInstance;

struct CSLList {
    std::shared_ptr<std::vector<CSLValue>> items;
    CSLList();
    explicit CSLList(std::vector<CSLValue> v);
    int64_t len() const;
    void push(const CSLValue& v);
    CSLValue pop();
    const CSLValue& at(int64_t idx) const;
};

struct CSLStruct {
    std::shared_ptr<std::vector<StructEntry>> entries;
    CSLStruct();
    explicit CSLStruct(std::vector<StructEntry> v);
    int64_t len() const;
    CSLValue get(const CSLValue& key) const;
    const StructEntry& at(int64_t idx) const;
};

struct CSLInstance {
    std::string cls_name;
    std::shared_ptr<std::unordered_map<std::string, CSLValue>> fields;
    CSLInstance();
    explicit CSLInstance(std::string name);
    CSLValue get_field(const std::string& k) const;
    void set_field(const std::string& k, const CSLValue& v);
};

struct CSLValue {
    using Storage = std::variant<
        CSLUndefinedTag,
        CSLNullTag,
        int64_t,
        double,
        std::string,
        bool,
        Bin,
        Hex,
        RGB,
        HSV,
        CSLList,
        CSLStruct,
        CSLInstance
    >;
    Storage data;

    CSLValue() : data(CSLUndefinedTag{}) {}
    CSLValue(CSLUndefinedTag t) : data(t) {}
    CSLValue(CSLNullTag t) : data(t) {}
    CSLValue(int v) : data(static_cast<int64_t>(v)) {}
    CSLValue(int64_t v) : data(v) {}
    CSLValue(double v) : data(v) {}
    CSLValue(std::string v) : data(std::move(v)) {}
    CSLValue(const char* v) : data(std::string(v)) {}
    CSLValue(bool v) : data(v) {}
    CSLValue(Bin v) : data(std::move(v)) {}
    CSLValue(Hex v) : data(std::move(v)) {}
    CSLValue(RGB v) : data(v) {}
    CSLValue(HSV v) : data(v) {}
    CSLValue(CSLList v) : data(std::move(v)) {}
    CSLValue(CSLStruct v) : data(std::move(v)) {}
    CSLValue(CSLInstance v) : data(std::move(v)) {}

    static CSLValue make_null() { return CSLValue(CSLNullTag{}); }
    static CSLValue make_undefined() { return CSLValue(CSLUndefinedTag{}); }

    bool is_undefined() const { return std::holds_alternative<CSLUndefinedTag>(data); }
    bool is_null() const { return std::holds_alternative<CSLNullTag>(data); }
    bool is_empty() const { return is_undefined() || is_null(); }
    bool is_int() const { return std::holds_alternative<int64_t>(data); }
    bool is_double() const { return std::holds_alternative<double>(data); }
    bool is_num() const { return is_int() || is_double(); }
    bool is_str() const { return std::holds_alternative<std::string>(data); }
    bool is_bool() const { return std::holds_alternative<bool>(data); }
    bool is_list() const { return std::holds_alternative<CSLList>(data); }
    bool is_struct() const { return std::holds_alternative<CSLStruct>(data); }
    bool is_instance() const { return std::holds_alternative<CSLInstance>(data); }

    std::string type_name() const {
        if (is_undefined()) return "undefined";
        if (is_null()) return "NULL";
        if (is_bool()) return "bool";
        if (is_int()) return "int";
        if (is_double()) return "double";
        if (is_str()) return "str";
        if (std::holds_alternative<Bin>(data)) return "bin";
        if (std::holds_alternative<Hex>(data)) return "hex";
        if (std::holds_alternative<RGB>(data)) return "rgb";
        if (std::holds_alternative<HSV>(data)) return "hsv";
        if (is_list()) return "List";
        if (is_struct()) return "Struct";
        if (is_instance()) return std::get<CSLInstance>(data).cls_name;
        return "unknown";
    }

    bool truthy() const {
        if (is_empty()) return false;
        if (is_bool()) return std::get<bool>(data);
        if (is_int()) return std::get<int64_t>(data) != 0;
        if (is_double()) return std::get<double>(data) != 0.0;
        if (is_str()) return !std::get<std::string>(data).empty();
        if (is_list()) return std::get<CSLList>(data).len() > 0;
        if (is_struct()) return std::get<CSLStruct>(data).len() > 0;
        return true;
    }

    double to_double() const {
        if (is_null()) throw CSLError("NullErr", "Cannot convert NULL to number");
        if (is_undefined()) throw CSLError("UndefinedErr", "Cannot convert undefined to number");
        if (is_int()) return static_cast<double>(std::get<int64_t>(data));
        if (is_double()) return std::get<double>(data);
        if (is_bool()) return std::get<bool>(data) ? 1.0 : 0.0;
        if (is_str()) {
            try { return std::stod(std::get<std::string>(data)); }
            catch (...) { throw CSLError("TypeErr", "Cannot convert '" + std::get<std::string>(data) + "' to double"); }
        }
        throw CSLError("TypeErr", "Cannot convert " + type_name() + " to number");
    }

    int64_t to_int() const {
        if (is_null()) throw CSLError("NullErr", "Cannot convert NULL to int");
        if (is_undefined()) throw CSLError("UndefinedErr", "Cannot convert undefined to int");
        if (is_int()) return std::get<int64_t>(data);
        if (is_double()) return static_cast<int64_t>(std::get<double>(data));
        if (is_bool()) return std::get<bool>(data) ? 1 : 0;
        if (is_str()) {
            try { return std::stoll(std::get<std::string>(data)); }
            catch (...) { throw CSLError("TypeErr", "Cannot convert '" + std::get<std::string>(data) + "' to int"); }
        }
        if (std::holds_alternative<Bin>(data)) return std::get<Bin>(data).value;
        if (std::holds_alternative<Hex>(data)) return std::get<Hex>(data).value;
        throw CSLError("TypeErr", "Cannot convert " + type_name() + " to int");
    }

    std::string to_string() const;

    CSLValue cast_to(const std::string& ty) const {
        if (is_empty() || ty.empty()) return *this;
        if (ty == "int") return CSLValue(to_int());
        if (ty == "double" || ty == "float") return CSLValue(to_double());
        if (ty == "str") return CSLValue(to_string());
        if (ty == "bool") {
            if (is_str()) {
                std::string s = std::get<std::string>(data);
                std::transform(s.begin(), s.end(), s.begin(), ::tolower);
                return CSLValue(s == "true" || s == "1" || s == "yes");
            }
            return CSLValue(truthy());
        }
        if (ty == "bin") {
            if (std::holds_alternative<Bin>(data)) return *this;
            if (is_str()) return CSLValue(Bin(std::get<std::string>(data)));
            return CSLValue(Bin(to_int()));
        }
        if (ty == "hex") {
            if (std::holds_alternative<Hex>(data)) return *this;
            if (is_str()) return CSLValue(Hex(std::get<std::string>(data)));
            return CSLValue(Hex(to_int()));
        }
        return *this;
    }

    bool equals(const CSLValue& o) const {
        if (is_null() && o.is_null()) return true;
        if (is_undefined() && o.is_undefined()) return true;
        if (is_empty() || o.is_empty()) return false;
        if (is_bool() && o.is_bool()) return std::get<bool>(data) == std::get<bool>(o.data);
        if (is_num() && o.is_num()) return std::fabs(to_double() - o.to_double()) < 1e-12;
        if (is_str() && o.is_str()) return std::get<std::string>(data) == std::get<std::string>(o.data);
        if (std::holds_alternative<Bin>(data) && std::holds_alternative<Bin>(o.data))
            return std::get<Bin>(data) == std::get<Bin>(o.data);
        if (std::holds_alternative<Hex>(data) && std::holds_alternative<Hex>(o.data))
            return std::get<Hex>(data) == std::get<Hex>(o.data);
        if (std::holds_alternative<RGB>(data) && std::holds_alternative<RGB>(o.data))
            return std::get<RGB>(data) == std::get<RGB>(o.data);
        if (std::holds_alternative<HSV>(data) && std::holds_alternative<HSV>(o.data))
            return std::get<HSV>(data) == std::get<HSV>(o.data);
        return false;
    }
};

struct StructEntry {
    CSLValue k;
    CSLValue v;
    StructEntry(CSLValue key, CSLValue val) : k(std::move(key)), v(std::move(val)) {}
    CSLValue key() const { return k; }
    CSLValue value() const { return v; }
};

inline CSLList::CSLList() : items(std::make_shared<std::vector<CSLValue>>()) {}
inline CSLList::CSLList(std::vector<CSLValue> v) : items(std::make_shared<std::vector<CSLValue>>(std::move(v))) {}
inline int64_t CSLList::len() const { return static_cast<int64_t>(items->size()); }
inline void CSLList::push(const CSLValue& v) { items->push_back(v); }
inline CSLValue CSLList::pop() {
    if (items->empty()) throw CSLError("IndexErr", "Cannot pop from an empty list");
    CSLValue v = items->back();
    items->pop_back();
    return v;
}
inline const CSLValue& CSLList::at(int64_t idx) const {
    if (idx < 0 || static_cast<size_t>(idx) >= items->size())
        throw CSLError("IndexErr", "List index out of range");
    return (*items)[static_cast<size_t>(idx)];
}

inline CSLStruct::CSLStruct() : entries(std::make_shared<std::vector<StructEntry>>()) {}
inline CSLStruct::CSLStruct(std::vector<StructEntry> v) : entries(std::make_shared<std::vector<StructEntry>>(std::move(v))) {}
inline int64_t CSLStruct::len() const { return static_cast<int64_t>(entries->size()); }
inline CSLValue CSLStruct::get(const CSLValue& key) const {
    for (const auto& e : *entries) {
        if (e.k.equals(key)) return e.v;
    }
    return CSLValue::make_undefined();
}
inline const StructEntry& CSLStruct::at(int64_t idx) const {
    if (idx < 0 || static_cast<size_t>(idx) >= entries->size())
        throw CSLError("IndexErr", "Struct index out of range");
    return (*entries)[static_cast<size_t>(idx)];
}

inline CSLInstance::CSLInstance()
    : fields(std::make_shared<std::unordered_map<std::string, CSLValue>>()) {}
inline CSLInstance::CSLInstance(std::string name)
    : cls_name(std::move(name)), fields(std::make_shared<std::unordered_map<std::string, CSLValue>>()) {}
inline CSLValue CSLInstance::get_field(const std::string& k) const {
    auto it = fields->find(k);
    if (it == fields->end()) return CSLValue::make_undefined();
    return it->second;
}
inline void CSLInstance::set_field(const std::string& k, const CSLValue& v) {
    (*fields)[k] = v;
}

inline std::string format_double_clean(double d) {
    if (std::fabs(d - std::round(d)) < 1e-12 && std::fabs(d) < 1e15) {
        std::ostringstream oss;
        oss << static_cast<int64_t>(std::round(d)) << ".0";
        return oss.str();
    }
    std::ostringstream oss;
    oss << std::setprecision(10) << d;
    return oss.str();
}

inline std::string CSLValue::to_string() const {
    if (is_undefined()) return "undefined";
    if (is_null()) return "NULL";
    if (is_bool()) return std::get<bool>(data) ? "true" : "false";
    if (is_int()) return std::to_string(std::get<int64_t>(data));
    if (is_double()) return format_double_clean(std::get<double>(data));
    if (is_str()) return std::get<std::string>(data);
    if (std::holds_alternative<Bin>(data)) return std::get<Bin>(data).to_string();
    if (std::holds_alternative<Hex>(data)) return std::get<Hex>(data).to_string();
    if (std::holds_alternative<RGB>(data)) return std::get<RGB>(data).to_string();
    if (std::holds_alternative<HSV>(data)) return std::get<HSV>(data).to_string();
    if (is_list()) {
        const auto& items = *std::get<CSLList>(data).items;
        std::string s = "[";
        for (size_t i = 0; i < items.size(); ++i) {
            if (i) s += ", ";
            s += items[i].to_string();
        }
        return s + "]";
    }
    if (is_struct()) {
        const auto& entries = *std::get<CSLStruct>(data).entries;
        std::string s = "{";
        for (size_t i = 0; i < entries.size(); ++i) {
            if (i) s += ", ";
            s += entries[i].k.to_string() + ": " + entries[i].v.to_string();
        }
        return s + "}";
    }
    if (is_instance()) {
        return "<" + std::get<CSLInstance>(data).cls_name + " instance>";
    }
    return "";
}

// ===========================================================================
// Operators & Core Helpers
// ===========================================================================
inline CSLValue csl_add(const CSLValue& a, const CSLValue& b) {
    if (a.is_str() || b.is_str()) return CSLValue(a.to_string() + b.to_string());
    if (a.is_empty() || b.is_empty())
        throw CSLError("TypeErr", "Cannot apply '+' to " + a.type_name() + " and " + b.type_name());
    if (a.is_int() && b.is_int()) return CSLValue(std::get<int64_t>(a.data) + std::get<int64_t>(b.data));
    return CSLValue(a.to_double() + b.to_double());
}

inline CSLValue csl_sub(const CSLValue& a, const CSLValue& b) {
    if (a.is_empty() || b.is_empty())
        throw CSLError("TypeErr", "Cannot apply '-' to " + a.type_name() + " and " + b.type_name());
    if (a.is_int() && b.is_int()) return CSLValue(std::get<int64_t>(a.data) - std::get<int64_t>(b.data));
    return CSLValue(a.to_double() - b.to_double());
}

inline CSLValue csl_mul(const CSLValue& a, const CSLValue& b) {
    if (a.is_empty() || b.is_empty())
        throw CSLError("TypeErr", "Cannot apply '*' to " + a.type_name() + " and " + b.type_name());
    if (a.is_int() && b.is_int()) return CSLValue(std::get<int64_t>(a.data) * std::get<int64_t>(b.data));
    return CSLValue(a.to_double() * b.to_double());
}

inline CSLValue csl_div(const CSLValue& a, const CSLValue& b) {
    if (a.is_empty() || b.is_empty())
        throw CSLError("TypeErr", "Cannot apply '/' to " + a.type_name() + " and " + b.type_name());
    double r = b.to_double();
    if (r == 0.0) throw CSLError("DivisionByZeroErr", "cannot divide by zero");
    return CSLValue(a.to_double() / r);
}

inline CSLValue csl_mod(const CSLValue& a, const CSLValue& b) {
    if (a.is_empty() || b.is_empty())
        throw CSLError("TypeErr", "Cannot apply '%' to " + a.type_name() + " and " + b.type_name());
    if (a.is_int() && b.is_int()) {
        int64_t r = std::get<int64_t>(b.data);
        if (r == 0) throw CSLError("DivisionByZeroErr", "cannot modulo by zero");
        return CSLValue(std::get<int64_t>(a.data) % r);
    }
    double r = b.to_double();
    if (r == 0.0) throw CSLError("DivisionByZeroErr", "cannot modulo by zero");
    return CSLValue(std::fmod(a.to_double(), r));
}

inline CSLValue csl_neg(const CSLValue& a) {
    if (a.is_empty()) throw CSLError("TypeErr", "Cannot negate " + a.type_name());
    if (a.is_int()) return CSLValue(-std::get<int64_t>(a.data));
    return CSLValue(-a.to_double());
}

inline CSLValue csl_pos(const CSLValue& a) {
    if (a.is_empty()) throw CSLError("TypeErr", "Cannot apply '+' to " + a.type_name());
    return a;
}

inline CSLValue csl_not(const CSLValue& a) {
    return CSLValue(!a.truthy());
}

inline void ensure_cmp(const std::string& op, const CSLValue& a, const CSLValue& b) {
    if (a.is_empty() || b.is_empty())
        throw CSLError("TypeErr", "Cannot apply '" + op + "' to " + a.type_name() + " and " + b.type_name());
}

inline CSLValue csl_eq(const CSLValue& a, const CSLValue& b) { return CSLValue(a.equals(b)); }
inline CSLValue csl_neq(const CSLValue& a, const CSLValue& b) { return CSLValue(!a.equals(b)); }

inline CSLValue csl_lt(const CSLValue& a, const CSLValue& b) {
    ensure_cmp("<", a, b);
    if (a.is_str() && b.is_str()) return CSLValue(std::get<std::string>(a.data) < std::get<std::string>(b.data));
    return CSLValue(a.to_double() < b.to_double());
}
inline CSLValue csl_gt(const CSLValue& a, const CSLValue& b) {
    ensure_cmp(">", a, b);
    if (a.is_str() && b.is_str()) return CSLValue(std::get<std::string>(a.data) > std::get<std::string>(b.data));
    return CSLValue(a.to_double() > b.to_double());
}
inline CSLValue csl_le(const CSLValue& a, const CSLValue& b) {
    ensure_cmp("<=", a, b);
    if (a.is_str() && b.is_str()) return CSLValue(std::get<std::string>(a.data) <= std::get<std::string>(b.data));
    return CSLValue(a.to_double() <= b.to_double());
}
inline CSLValue csl_ge(const CSLValue& a, const CSLValue& b) {
    ensure_cmp(">=", a, b);
    if (a.is_str() && b.is_str()) return CSLValue(std::get<std::string>(a.data) >= std::get<std::string>(b.data));
    return CSLValue(a.to_double() >= b.to_double());
}

inline CSLValue csl_bigger(const CSLValue& a, const CSLValue& b) { return csl_gt(a, b); }
inline CSLValue csl_smaller(const CSLValue& a, const CSLValue& b) { return csl_lt(a, b); }
inline CSLValue csl_equals(const CSLValue& a, const CSLValue& b) { return csl_eq(a, b); }
inline CSLValue csl_bigger_or_equals(const CSLValue& a, const CSLValue& b) { return csl_ge(a, b); }
inline CSLValue csl_smaller_or_equals(const CSLValue& a, const CSLValue& b) { return csl_le(a, b); }

inline CSLValue csl_output(const std::vector<CSLValue>& args) {
    for (const auto& a : args) {
        std::cout << a.to_string() << std::endl;
    }
    std::cout.flush();
    return CSLValue::make_undefined();
}

inline CSLValue csl_uinput(const std::vector<CSLValue>& args) {
    if (!args.empty()) {
        std::cout << args[0].to_string() << std::flush;
    }
    std::string line;
    if (!std::getline(std::cin, line)) return CSLValue(std::string(""));
    if (!line.empty() && line.back() == '\r') line.pop_back();
    return CSLValue(line);
}

inline CSLValue csl_type(const CSLValue& v) { return CSLValue(v.type_name()); }
inline int64_t csl_sizeof_raw(const CSLValue& v) {
    if (v.is_empty()) return 0;
    if (v.is_bool()) return 1;
    if (v.is_int() || v.is_double()) return 8;
    if (v.is_str()) return static_cast<int64_t>(std::get<std::string>(v.data).size());
    if (std::holds_alternative<Bin>(v.data) || std::holds_alternative<Hex>(v.data)) return 8;
    if (std::holds_alternative<RGB>(v.data)) return 3;
    if (std::holds_alternative<HSV>(v.data)) return 24;
    if (v.is_list()) {
        int64_t total = 0;
        for (const auto& item : *std::get<CSLList>(v.data).items) total += csl_sizeof_raw(item);
        return total;
    }
    if (v.is_struct()) {
        int64_t total = 0;
        for (const auto& e : *std::get<CSLStruct>(v.data).entries) {
            total += csl_sizeof_raw(e.k) + csl_sizeof_raw(e.v);
        }
        return total;
    }
    if (v.is_instance()) {
        int64_t total = 0;
        for (const auto& kv : *std::get<CSLInstance>(v.data).fields) {
            total += csl_sizeof_raw(kv.second);
        }
        return total;
    }
    return 0;
}
inline CSLValue csl_sizeof(const CSLValue& v) { return CSLValue(csl_sizeof_raw(v)); }
inline CSLValue csl_is_null(const CSLValue& v) { return CSLValue(v.is_null()); }
inline CSLValue csl_is_undefined(const CSLValue& v) { return CSLValue(v.is_undefined()); }

// Scoped environment with declared type tracking
using CSLMethodFn = std::function<CSLValue(std::vector<CSLValue>)>;
inline std::unordered_map<std::string, std::unordered_map<std::string, CSLMethodFn>>& class_registry() {
    static std::unordered_map<std::string, std::unordered_map<std::string, CSLMethodFn>> reg;
    return reg;
}

inline std::unordered_map<std::string, CSLValue>& global_env() {
    static std::unordered_map<std::string, CSLValue> g;
    return g;
}

inline std::unordered_map<std::string, std::string>& global_types() {
    static std::unordered_map<std::string, std::string> gt;
    return gt;
}

inline CSLValue env_get(
    const std::unordered_map<std::string, CSLValue>& env,
    const std::string& name
) {
    auto it = env.find(name);
    if (it != env.end()) return it->second;
    auto git = global_env().find(name);
    if (git != global_env().end()) return git->second;
    throw CSLError("NameErr", "Undefined variable '" + name + "'");
}

inline void env_decl(
    std::unordered_map<std::string, CSLValue>& env,
    std::unordered_map<std::string, std::string>& types,
    const std::string& name,
    const std::string& ty,
    const CSLValue& val
) {
    types[name] = ty;
    env[name] = val.cast_to(ty);
}

inline void env_set(
    std::unordered_map<std::string, CSLValue>& env,
    std::unordered_map<std::string, std::string>& types,
    const std::string& name,
    const CSLValue& val
) {
    auto tit = types.find(name);
    std::string ty = (tit != types.end()) ? tit->second : "";
    env[name] = val.cast_to(ty);
}

inline CSLValue csl_index(const CSLValue& obj, const std::string& member, const CSLValue& key) {
    if (obj.is_null()) throw CSLError("NullErr", "Cannot index NULL");
    if (obj.is_undefined()) throw CSLError("UndefinedErr", "Cannot index undefined");
    if (member.empty()) {
        if (obj.is_instance()) {
            return std::get<CSLInstance>(obj.data).get_field(key.to_string());
        }
        if (obj.is_list()) {
            return std::get<CSLList>(obj.data).at(key.to_int());
        }
        if (obj.is_struct()) {
            return std::get<CSLStruct>(obj.data).get(key);
        }
        throw CSLError("TypeErr", "Object of type '" + obj.type_name() + "' is not indexable");
    }
    if (member == "idx") {
        if (obj.is_list()) {
            return std::get<CSLList>(obj.data).at(key.to_int());
        }
        if (obj.is_struct()) {
            const auto& entry = std::get<CSLStruct>(obj.data).at(key.to_int());
            // Pack as StructEntry inside a 1-element helper via CSLStruct
            CSLStruct wrap({entry});
            return CSLValue(wrap);
        }
    }
    throw CSLError("AttrErr", "Unknown index member '." + member + "[]'");
}

inline CSLValue csl_call_method(
    const CSLValue& obj,
    const std::string& name,
    const std::vector<CSLValue>& args
) {
    if (obj.is_null()) throw CSLError("NullErr", "Cannot call '." + name + "()' on NULL");
    if (obj.is_undefined()) throw CSLError("UndefinedErr", "Cannot call '." + name + "()' on undefined");

    if (obj.is_instance()) {
        const auto& inst = std::get<CSLInstance>(obj.data);
        auto cit = class_registry().find(inst.cls_name);
        if (cit != class_registry().end()) {
            auto mit = cit->second.find(name);
            if (mit != cit->second.end()) {
                std::vector<CSLValue> full;
                full.reserve(args.size() + 1);
                full.push_back(obj);
                for (const auto& a : args) full.push_back(a);
                return mit->second(full);
            }
        }
        throw CSLError("AttrErr", "Class '" + inst.cls_name + "' has no method '" + name + "'");
    }
    if (std::holds_alternative<RGB>(obj.data)) {
        const auto& rgb = std::get<RGB>(obj.data);
        if (name == "to_hex") return CSLValue(rgb.to_hex());
        if (name == "to_hsv") return CSLValue(rgb.to_hsv());
    }
    if (std::holds_alternative<HSV>(obj.data)) {
        const auto& hsv = std::get<HSV>(obj.data);
        if (name == "to_rgb") return CSLValue(hsv.to_rgb());
    }
    if (obj.is_num()) {
        if (name == "to_hex") return CSLValue(Hex(obj.to_int()).to_string());
        if (name == "to_bin") return CSLValue(Bin(obj.to_int()).to_string());
    }
    if (std::holds_alternative<Bin>(obj.data) && name == "to_hex") {
        return CSLValue(Hex(std::get<Bin>(obj.data).value).to_string());
    }
    if (std::holds_alternative<Hex>(obj.data) && name == "to_bin") {
        return CSLValue(Bin(std::get<Hex>(obj.data).value).to_string());
    }
    if (obj.is_list()) {
        auto lst = std::get<CSLList>(obj.data);
        if (name == "len") return CSLValue(lst.len());
        if (name == "push") {
            if (!args.empty()) lst.push(args[0]);
            return CSLValue::make_undefined();
        }
        if (name == "pop") return lst.pop();
    }
    if (obj.is_struct()) {
        const auto& st = std::get<CSLStruct>(obj.data);
        if (name == "len") return CSLValue(st.len());
        if (name == "key" && st.len() >= 1) return st.at(0).key();
        if (name == "value" && st.len() >= 1) return st.at(0).value();
        if (name == "get" && !args.empty()) return st.get(args[0]);
    }
    throw CSLError("AttrErr", "Type '" + obj.type_name() + "' has no method '" + name + "'");
}

} // namespace csl
