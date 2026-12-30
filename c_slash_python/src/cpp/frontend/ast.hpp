#pragma once

#include <memory>
#include <string>
#include <utility>
#include <vector>

namespace cslc {

struct Expr;
struct Stmt;
using ExprPtr = std::shared_ptr<Expr>;
using StmtPtr = std::shared_ptr<Stmt>;

struct Expr {
    enum Kind {
        INT,
        FLOAT,
        STR,
        BOOL,
        HEX,
        BIN,
        NULL_LIT,
        UNDEFINED_LIT,
        ID,
        VI,
        RAW_MATH,
        RAW_DER,
        RAW_INTEGRAL,
        RAW_EQ,
        RAW_QEQ,
        RAW_PEQ,
        UNARY,
        BINARY,
        INDEX,
        METHOD,
        CALL,
    } kind;

    std::string text;
    std::string member;
    long long int_val = 0;
    double float_val = 0.0;
    bool bool_val = false;
    ExprPtr left;
    ExprPtr right;
    std::vector<ExprPtr> args;
};

struct Param {
    std::string name;
    std::string type;
};

struct GuiProp {
    enum Kind { STR, INT, FLOAT, BOOL, NULL_VAL, UNDEF_VAL, IDENT, VAR_REF, FONT, ONCLICK_KW, ONCLICK_CALL } kind = STR;
    std::string str_val;
    std::string str_val2;
    long long int_val = 0;
    double float_val = 0.0;
    bool bool_val = false;
    std::vector<ExprPtr> call_args;
};

struct GuiWidgetNode {
    std::string kind; // "label", "button", "input"
    bool text_is_var = false;
    bool text_is_expr = false;
    bool text_is_null = false;
    bool text_is_undef = false;
    std::string text_str;
    ExprPtr text_expr;
    std::vector<std::pair<std::string, GuiProp>> props;
};

struct GuiFormNode {
    std::vector<std::pair<std::string, GuiProp>> opts;
    std::vector<GuiWidgetNode> widgets;
};

struct Stmt {
    enum Kind {
        IMPORT,
        FUNC,
        CLASS,
        VAR_DECL,
        VAR_CTOR,
        COUNTER,
        LIST_DECL,
        STRUCT_DECL,
        ASSIGN,
        RETURN,
        EXPR,
        IF,
        FOR,
        FOREACH,
        WHILE,
        TRY,
        GUI_MAIN,
    } kind;

    std::string name;
    std::string type_name;
    std::string container;
    std::vector<Param> params;
    std::vector<StmtPtr> body;
    std::vector<StmtPtr> else_body;
    std::vector<StmtPtr> methods;
    StmtPtr init_stmt;
    ExprPtr expr;
    ExprPtr cond;
    ExprPtr step;
    std::vector<ExprPtr> items;
    std::vector<std::pair<ExprPtr, ExprPtr>> entries;
    std::vector<std::pair<std::string, std::vector<StmtPtr>>> catches;
    // GUI
    std::vector<ExprPtr> win_args;
    std::vector<std::pair<std::string, ExprPtr>> win_opts;
    std::vector<GuiFormNode> forms;
};

} // namespace cslc
