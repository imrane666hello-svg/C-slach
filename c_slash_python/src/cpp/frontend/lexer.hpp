#pragma once

#include "token.hpp"

#include <algorithm>
#include <cctype>
#include <stdexcept>
#include <string>
#include <utility>
#include <vector>

namespace cslc {

struct CompileError : public std::runtime_error {
    std::string err_type;
    CompileError(std::string type, const std::string& msg)
        : std::runtime_error(msg), err_type(std::move(type)) {}
};

inline std::vector<Token> tokenize(const std::string& src) {
    static const std::pair<std::string, TokenKind> kRawWords[] = {
        {"eval_expr", TokenKind::RAW_EVAL_EXPR},
        {"ari", TokenKind::RAW_ARI},
        {"first_der", TokenKind::RAW_FIRST_DER},
        {"integral", TokenKind::RAW_INTEGRAL},
        {"peq", TokenKind::RAW_PEQ},
        {"qeq", TokenKind::RAW_QEQ},
        {"eq", TokenKind::RAW_EQ},
    };

    std::vector<Token> out;
    size_t pos = 0;
    size_t n = src.size();
    int line = 1;

    auto is_ident_char = [](unsigned char c) { return std::isalnum(c) || c == '_'; };

    auto match_word = [&](const std::string& w) -> bool {
        if (pos + w.size() > n) return false;
        if (src.compare(pos, w.size(), w) != 0) return false;
        size_t after = pos + w.size();
        if (after < n && is_ident_char(static_cast<unsigned char>(src[after]))) return false;
        return true;
    };

    while (pos < n) {
        unsigned char ch = static_cast<unsigned char>(src[pos]);
        if (std::isspace(ch)) {
            if (ch == '\n') ++line;
            ++pos;
            continue;
        }
        // Multi-line C/ comment: //** ... **//
        if (src.compare(pos, 4, "//**") == 0) {
            pos += 4;
            while (pos < n && src.compare(pos, 4, "**//") != 0) {
                if (src[pos] == '\n') ++line;
                ++pos;
            }
            pos = std::min(n, pos + 4);
            continue;
        }
        // Block comment: /* ... */
        if (src.compare(pos, 2, "/*") == 0) {
            pos += 2;
            while (pos < n && src.compare(pos, 2, "*/") != 0) {
                if (src[pos] == '\n') ++line;
                ++pos;
            }
            pos = std::min(n, pos + 2);
            continue;
        }
        // Single-line comment: // ...
        if (src.compare(pos, 2, "//") == 0) {
            pos += 2;
            while (pos < n && src[pos] != '\n') ++pos;
            continue;
        }

        // Raw math / calculus payloads
        bool matched_raw = false;
        for (const auto& [rw, rk] : kRawWords) {
            if (match_word(rw)) {
                size_t save_pos = pos;
                int save_line = line;
                pos += rw.size();
                while (pos < n && std::isspace(static_cast<unsigned char>(src[pos]))) {
                    if (src[pos] == '\n') ++line;
                    ++pos;
                }
                char open_ch = (rw == "eval_expr") ? '[' : '(';
                char close_ch = (rw == "eval_expr") ? ']' : ')';
                if (pos < n && src[pos] == open_ch) {
                    ++pos;
                    size_t start = pos;
                    int depth = 1;
                    while (pos < n && depth > 0) {
                        if (src[pos] == '\n') ++line;
                        if (src[pos] == open_ch) ++depth;
                        else if (src[pos] == close_ch) --depth;
                        if (depth > 0) ++pos;
                    }
                    if (depth != 0) {
                        throw CompileError("SyntaxErr", "Line " + std::to_string(save_line) + ": unterminated " + rw + open_ch + "..." + close_ch);
                    }
                    out.push_back({rk, src.substr(start, pos - start), save_line});
                    ++pos;
                    matched_raw = true;
                    break;
                }
                pos = save_pos;
                line = save_line;
            }
        }
        if (matched_raw) continue;

        // Strings
        if (ch == '"') {
            int start_line = line;
            ++pos;
            std::string buf;
            while (pos < n && src[pos] != '"') {
                if (src[pos] == '\\' && pos + 1 < n) {
                    ++pos;
                    char e = src[pos++];
                    if (e == 'n') buf.push_back('\n');
                    else if (e == 't') buf.push_back('\t');
                    else if (e == 'r') buf.push_back('\r');
                    else buf.push_back(e);
                } else {
                    if (src[pos] == '\n') ++line;
                    buf.push_back(src[pos++]);
                }
            }
            if (pos >= n) {
                throw CompileError("SyntaxErr", "Line " + std::to_string(start_line) + ": unterminated string");
            }
            ++pos;
            out.push_back({TokenKind::STR, buf, start_line});
            continue;
        }

        // Numbers (hex, bin, float, int)
        if (std::isdigit(ch)) {
            size_t start = pos;
            if (ch == '0' && pos + 1 < n && (src[pos + 1] == 'x' || src[pos + 1] == 'X')) {
                pos += 2;
                while (pos < n && std::isxdigit(static_cast<unsigned char>(src[pos]))) ++pos;
                out.push_back({TokenKind::HEX, src.substr(start, pos - start), line});
            } else if (ch == '0' && pos + 1 < n && (src[pos + 1] == 'b' || src[pos + 1] == 'B')) {
                pos += 2;
                while (pos < n && (src[pos] == '0' || src[pos] == '1')) ++pos;
                out.push_back({TokenKind::BIN, src.substr(start, pos - start), line});
            } else {
                bool is_float = false;
                while (pos < n && std::isdigit(static_cast<unsigned char>(src[pos]))) ++pos;
                if (pos + 1 < n && src[pos] == '.' && std::isdigit(static_cast<unsigned char>(src[pos + 1]))) {
                    is_float = true;
                    ++pos;
                    while (pos < n && std::isdigit(static_cast<unsigned char>(src[pos]))) ++pos;
                }
                out.push_back({is_float ? TokenKind::FLOAT : TokenKind::INT, src.substr(start, pos - start), line});
            }
            continue;
        }

        // Identifiers & dedicated keywords (NULL, undefined)
        if (std::isalpha(ch) || ch == '_') {
            size_t start = pos;
            while (pos < n && is_ident_char(static_cast<unsigned char>(src[pos]))) ++pos;
            std::string word = src.substr(start, pos - start);
            if (word == "NULL") out.push_back({TokenKind::KW_NULL, word, line});
            else if (word == "undefined") out.push_back({TokenKind::KW_UNDEFINED, word, line});
            else out.push_back({TokenKind::IDENT, word, line});
            continue;
        }

        // Two-char operators
        if (pos + 1 < n) {
            std::string two = src.substr(pos, 2);
            if (two == "==" || two == "!=" || two == "<=" || two == ">=" || two == "&&" || two == "||") {
                out.push_back({TokenKind::OP, two, line});
                pos += 2;
                continue;
            }
        }

        char c = src[pos++];
        std::string s(1, c);
        switch (c) {
            case '@': out.push_back({TokenKind::AT, s, line}); break;
            case ':': out.push_back({TokenKind::COLON, s, line}); break;
            case ';': out.push_back({TokenKind::SEMI, s, line}); break;
            case ',': out.push_back({TokenKind::COMMA, s, line}); break;
            case '.': out.push_back({TokenKind::DOT, s, line}); break;
            case '(': out.push_back({TokenKind::LPAREN, s, line}); break;
            case ')': out.push_back({TokenKind::RPAREN, s, line}); break;
            case '{': out.push_back({TokenKind::LBRACE, s, line}); break;
            case '}': out.push_back({TokenKind::RBRACE, s, line}); break;
            case '[': out.push_back({TokenKind::LBRACKET, s, line}); break;
            case ']': out.push_back({TokenKind::RBRACKET, s, line}); break;
            case '=': out.push_back({TokenKind::ASSIGN, s, line}); break;
            case '+': case '-': case '*': case '/': case '%': case '<': case '>': case '!':
                out.push_back({TokenKind::OP, s, line});
                break;
            default:
                throw CompileError("SyntaxErr", "Line " + std::to_string(line) + ": unexpected character '" + s + "'");
        }
    }

    out.push_back({TokenKind::END, "", line});
    return out;
}

} // namespace cslc
