#pragma once

#include <string>

namespace cslc {

enum class TokenKind {
    END,
    IDENT,
    INT,
    FLOAT,
    HEX,
    BIN,
    STR,
    KW_NULL,
    KW_UNDEFINED,
    RAW_EVAL_EXPR,
    RAW_ARI,
    RAW_FIRST_DER,
    RAW_INTEGRAL,
    RAW_EQ,
    RAW_QEQ,
    RAW_PEQ,
    AT,
    COLON,
    SEMI,
    COMMA,
    DOT,
    LPAREN,
    RPAREN,
    LBRACE,
    RBRACE,
    LBRACKET,
    RBRACKET,
    ASSIGN,
    OP,
};

struct Token {
    TokenKind kind = TokenKind::END;
    std::string text;
    int line = 1;
};

} // namespace cslc
