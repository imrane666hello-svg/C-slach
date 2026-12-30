#pragma once

#include "ast.hpp"
#include "lexer.hpp"

#include <algorithm>
#include <string>
#include <vector>

namespace cslc {

class Parser {
public:
    explicit Parser(std::vector<Token> toks) : toks_(std::move(toks)) {}

    std::vector<StmtPtr> parse_program() {
        std::vector<StmtPtr> out;
        while (!check(TokenKind::END)) {
            out.push_back(parse_stmt());
        }
        return out;
    }

    ExprPtr parse_expr() { return parse_or(); }

private:
    std::vector<Token> toks_;
    size_t pos_ = 0;

    Token peek(int off = 0) const {
        size_t idx = static_cast<size_t>(std::max(0, static_cast<int>(pos_) + off));
        return idx < toks_.size() ? toks_[idx] : toks_.back();
    }
    Token advance() { return toks_[pos_++]; }
    bool check(TokenKind k) const { return peek().kind == k; }
    bool check_id(const std::string& t) const { return peek().kind == TokenKind::IDENT && peek().text == t; }
    bool match(TokenKind k) {
        if (check(k)) { advance(); return true; }
        return false;
    }
    bool match_id(const std::string& t) {
        if (check_id(t)) { advance(); return true; }
        return false;
    }
    Token expect(TokenKind k, const std::string& msg) {
        if (!check(k)) {
            Token t = peek();
            throw CompileError("SyntaxErr", "Line " + std::to_string(t.line) + ": expected " + msg + ", got '" + t.text + "'");
        }
        return advance();
    }

    std::vector<StmtPtr> parse_block() {
        expect(TokenKind::LBRACE, "'{'");
        std::vector<StmtPtr> out;
        while (!check(TokenKind::RBRACE) && !check(TokenKind::END)) {
            out.push_back(parse_stmt());
        }
        expect(TokenKind::RBRACE, "'}'");
        return out;
    }

    StmtPtr parse_var_decl() {
        expect(TokenKind::IDENT, "'var'");
        std::string name = expect(TokenKind::IDENT, "variable name").text;
        expect(TokenKind::COLON, "':'");
        std::string ty = expect(TokenKind::IDENT, "type name").text;
        if ((ty == "rgb" || ty == "hsv") && match(TokenKind::LPAREN)) {
            auto s = std::make_shared<Stmt>();
            s->kind = Stmt::VAR_CTOR;
            s->name = name;
            s->type_name = ty;
            if (!check(TokenKind::RPAREN)) {
                s->items.push_back(parse_expr());
                while (match(TokenKind::COMMA)) s->items.push_back(parse_expr());
            }
            expect(TokenKind::RPAREN, "')'");
            return s;
        }
        auto s = std::make_shared<Stmt>();
        s->kind = Stmt::VAR_DECL;
        s->name = name;
        s->type_name = ty;
        if (!match(TokenKind::ASSIGN)) {
            auto undef = std::make_shared<Expr>();
            undef->kind = Expr::UNDEFINED_LIT;
            s->expr = undef;
            return s;
        }
        s->expr = parse_expr();
        return s;
    }

    StmtPtr parse_func() {
        expect(TokenKind::IDENT, "'func'");
        auto s = std::make_shared<Stmt>();
        s->kind = Stmt::FUNC;
        s->name = expect(TokenKind::IDENT, "function name").text;
        expect(TokenKind::LPAREN, "'('");
        if (!check(TokenKind::RPAREN)) {
            while (true) {
                Param p;
                p.name = expect(TokenKind::IDENT, "parameter name").text;
                if (match(TokenKind::COLON)) {
                    p.type = expect(TokenKind::IDENT, "parameter type").text;
                }
                s->params.push_back(std::move(p));
                if (!match(TokenKind::COMMA)) break;
            }
        }
        expect(TokenKind::RPAREN, "')'");
        s->body = parse_block();
        match(TokenKind::SEMI);
        return s;
    }

    GuiProp parse_gui_prop_val() {
        GuiProp p;
        Token t = peek();
        if (t.kind == TokenKind::KW_NULL) { advance(); p.kind = GuiProp::NULL_VAL; return p; }
        if (t.kind == TokenKind::KW_UNDEFINED) { advance(); p.kind = GuiProp::UNDEF_VAL; return p; }
        if (t.kind == TokenKind::STR) { advance(); p.kind = GuiProp::STR; p.str_val = t.text; return p; }
        if (t.kind == TokenKind::OP && t.text == "-" && (peek(1).kind == TokenKind::INT || peek(1).kind == TokenKind::FLOAT)) {
            advance();
            Token n = advance();
            if (n.kind == TokenKind::INT) { p.kind = GuiProp::INT; p.int_val = -std::stoll(n.text); }
            else { p.kind = GuiProp::FLOAT; p.float_val = -std::stod(n.text); }
            return p;
        }
        if (t.kind == TokenKind::INT) { advance(); p.kind = GuiProp::INT; p.int_val = std::stoll(t.text); return p; }
        if (t.kind == TokenKind::FLOAT) { advance(); p.kind = GuiProp::FLOAT; p.float_val = std::stod(t.text); return p; }
        if (t.kind == TokenKind::IDENT) {
            if (t.text == "true") { advance(); p.kind = GuiProp::BOOL; p.bool_val = true; return p; }
            if (t.text == "false") { advance(); p.kind = GuiProp::BOOL; p.bool_val = false; return p; }
            if (t.text == "var" && peek(1).kind == TokenKind::LPAREN) {
                advance(); advance();
                p.kind = GuiProp::VAR_REF;
                p.str_val = expect(TokenKind::IDENT, "variable name").text;
                expect(TokenKind::RPAREN, "')'");
                return p;
            }
            advance();
            p.kind = GuiProp::IDENT;
            p.str_val = t.text;
            return p;
        }
        throw CompileError("SyntaxErr", "Line " + std::to_string(t.line) + ": unexpected GUI property value '" + t.text + "'");
    }

    GuiProp parse_font_prop() {
        GuiProp p;
        p.kind = GuiProp::FONT;
        p.str_val = expect(TokenKind::IDENT, "font family").text;
        p.str_val2 = "normal";
        if (match(TokenKind::DOT)) {
            p.str_val2 = expect(TokenKind::IDENT, "font style").text;
        }
        return p;
    }

    GuiFormNode parse_gui_form() {
        GuiFormNode form;
        if (match(TokenKind::LPAREN)) {
            if (!check(TokenKind::RPAREN)) {
                while (true) {
                    std::string k = expect(TokenKind::IDENT, "form option").text;
                    expect(TokenKind::COLON, "':'");
                    form.opts.push_back({k, parse_gui_prop_val()});
                    if (!match(TokenKind::COMMA)) break;
                }
            }
            expect(TokenKind::RPAREN, "')'");
        }
        while (!check(TokenKind::END)) {
            if (match(TokenKind::AT)) {
                if (match_id("endform")) {
                    match(TokenKind::SEMI);
                    break;
                }
                throw CompileError("SyntaxErr", "Line " + std::to_string(peek().line) + ": expected 'endform'");
            }
            if (match_id("Label")) {
                GuiWidgetNode w;
                w.kind = "label";
                expect(TokenKind::LPAREN, "'('");
                if (!check(TokenKind::RPAREN)) {
                    if (match_id("var")) {
                        expect(TokenKind::LPAREN, "'('");
                        w.text_is_var = true;
                        w.text_str = expect(TokenKind::IDENT, "variable name").text;
                        expect(TokenKind::RPAREN, "')'");
                    } else if (match(TokenKind::KW_NULL)) {
                        w.text_is_null = true;
                    } else if (match(TokenKind::KW_UNDEFINED)) {
                        w.text_is_undef = true;
                    } else if (check(TokenKind::STR)) {
                        w.text_str = advance().text;
                    } else if (check(TokenKind::IDENT) && peek(1).kind == TokenKind::COLON) {
                        while (!check(TokenKind::RPAREN)) {
                            std::string k = expect(TokenKind::IDENT, "property name").text;
                            expect(TokenKind::COLON, "':'");
                            if (k == "font") w.props.push_back({k, parse_font_prop()});
                            else w.props.push_back({k, parse_gui_prop_val()});
                            if (!match(TokenKind::COMMA)) break;
                        }
                    } else {
                        w.text_is_expr = true;
                        w.text_expr = parse_expr();
                    }
                    while (match(TokenKind::COMMA)) {
                        if (check(TokenKind::RPAREN)) break;
                        std::string k = expect(TokenKind::IDENT, "property name").text;
                        expect(TokenKind::COLON, "':'");
                        if (k == "font") w.props.push_back({k, parse_font_prop()});
                        else w.props.push_back({k, parse_gui_prop_val()});
                    }
                }
                expect(TokenKind::RPAREN, "')'");
                match(TokenKind::SEMI);
                form.widgets.push_back(std::move(w));
            } else if (match_id("Button")) {
                GuiWidgetNode w;
                w.kind = "button";
                expect(TokenKind::LPAREN, "'('");
                if (!check(TokenKind::RPAREN)) {
                    while (!check(TokenKind::RPAREN)) {
                        std::string k = expect(TokenKind::IDENT, "property name").text;
                        expect(TokenKind::COLON, "':'");
                        if (k == "font") {
                            w.props.push_back({k, parse_font_prop()});
                        } else if (k == "onclick") {
                            GuiProp gp;
                            if (match(TokenKind::KW_NULL)) { gp.kind = GuiProp::NULL_VAL; }
                            else if (match(TokenKind::KW_UNDEFINED)) { gp.kind = GuiProp::UNDEF_VAL; }
                            else if (check(TokenKind::IDENT) && peek(1).kind == TokenKind::LPAREN) {
                                gp.kind = GuiProp::ONCLICK_CALL;
                                gp.str_val = advance().text;
                                advance();
                                if (!check(TokenKind::RPAREN)) {
                                    gp.call_args.push_back(parse_expr());
                                    while (match(TokenKind::COMMA)) gp.call_args.push_back(parse_expr());
                                }
                                expect(TokenKind::RPAREN, "')'");
                            } else {
                                gp.kind = GuiProp::ONCLICK_KW;
                                gp.str_val = expect(TokenKind::IDENT, "onclick handler").text;
                            }
                            w.props.push_back({k, std::move(gp)});
                        } else if (k == "transition") {
                            GuiProp gp = parse_gui_prop_val();
                            if (check(TokenKind::IDENT) && (peek().text == "ms" || peek().text == "s")) {
                                std::string unit = advance().text;
                                std::string base = (gp.kind == GuiProp::INT) ? std::to_string(gp.int_val) : gp.str_val;
                                gp.kind = GuiProp::STR;
                                gp.str_val = base + unit;
                            }
                            w.props.push_back({k, std::move(gp)});
                        } else {
                            w.props.push_back({k, parse_gui_prop_val()});
                        }
                        if (!match(TokenKind::COMMA)) break;
                    }
                }
                expect(TokenKind::RPAREN, "')'");
                match(TokenKind::SEMI);
                form.widgets.push_back(std::move(w));
            } else if (match_id("Input") || match_id("Entry")) {
                GuiWidgetNode w;
                w.kind = "input";
                expect(TokenKind::LPAREN, "'('");
                if (!check(TokenKind::RPAREN)) {
                    while (!check(TokenKind::RPAREN)) {
                        std::string k = expect(TokenKind::IDENT, "property name").text;
                        expect(TokenKind::COLON, "':'");
                        if (k == "font") w.props.push_back({k, parse_font_prop()});
                        else w.props.push_back({k, parse_gui_prop_val()});
                        if (!match(TokenKind::COMMA)) break;
                    }
                }
                expect(TokenKind::RPAREN, "')'");
                match(TokenKind::SEMI);
                form.widgets.push_back(std::move(w));
            } else if (match_id("TextBox") || match_id("Textbox")) {
                GuiWidgetNode w;
                w.kind = "textbox";
                expect(TokenKind::LPAREN, "'('");
                if (!check(TokenKind::RPAREN)) {
                    while (!check(TokenKind::RPAREN)) {
                        std::string k = expect(TokenKind::IDENT, "property name").text;
                        expect(TokenKind::COLON, "':'");
                        if (k == "font") w.props.push_back({k, parse_font_prop()});
                        else w.props.push_back({k, parse_gui_prop_val()});
                        if (!match(TokenKind::COMMA)) break;
                    }
                }
                expect(TokenKind::RPAREN, "')'");
                match(TokenKind::SEMI);
                form.widgets.push_back(std::move(w));
            } else if (check(TokenKind::RBRACE)) {
                break;
            } else {
                Token t = peek();
                throw CompileError("SyntaxErr", "Line " + std::to_string(t.line) + ": unexpected token '" + t.text + "' inside @form");
            }
        }
        return form;
    }

    StmtPtr parse_stmt() {
        if (match(TokenKind::AT)) {
            if (match_id("import")) {
                auto s = std::make_shared<Stmt>();
                s->kind = Stmt::IMPORT;
                s->name = expect(TokenKind::STR, "import path").text;
                match(TokenKind::SEMI);
                return s;
            }
            if (match_id("main")) {
                auto s = std::make_shared<Stmt>();
                s->kind = Stmt::GUI_MAIN;
                s->name = expect(TokenKind::IDENT, "Window").text;
                expect(TokenKind::LPAREN, "'('");
                if (!check(TokenKind::RPAREN)) {
                    while (true) {
                        if (check(TokenKind::IDENT) && peek(1).kind == TokenKind::COLON) {
                            std::string k = advance().text;
                            advance();
                            s->win_opts.push_back({k, parse_expr()});
                        } else {
                            s->win_args.push_back(parse_expr());
                        }
                        if (!match(TokenKind::COMMA)) break;
                    }
                }
                expect(TokenKind::RPAREN, "')'");
                expect(TokenKind::LBRACE, "'{'");
                while (!check(TokenKind::RBRACE) && !check(TokenKind::END)) {
                    if (match(TokenKind::AT) && match_id("form")) {
                        s->forms.push_back(parse_gui_form());
                    } else {
                        Token t = peek();
                        throw CompileError("SyntaxErr", "Line " + std::to_string(t.line) + ": expected '@form'");
                    }
                }
                expect(TokenKind::RBRACE, "'}'");
                match(TokenKind::SEMI);
                return s;
            }
            Token t = peek();
            throw CompileError("SyntaxErr", "Line " + std::to_string(t.line) + ": expected 'import' or 'main' after '@'");
        }

        if (check_id("func")) return parse_func();

        if (match_id("class")) {
            auto s = std::make_shared<Stmt>();
            s->kind = Stmt::CLASS;
            s->name = expect(TokenKind::IDENT, "class name").text;
            if (match(TokenKind::LPAREN)) match(TokenKind::RPAREN);
            expect(TokenKind::LBRACE, "'{'");
            while (!check(TokenKind::RBRACE) && !check(TokenKind::END)) {
                if (check_id("func")) s->methods.push_back(parse_func());
                else s->methods.push_back(parse_stmt());
            }
            expect(TokenKind::RBRACE, "'}'");
            match(TokenKind::SEMI);
            return s;
        }

        if (check_id("var") && peek(1).kind != TokenKind::LPAREN) {
            auto s = parse_var_decl();
            match(TokenKind::SEMI);
            return s;
        }

        if (match_id("new")) {
            if (match_id("counter")) {
                auto s = std::make_shared<Stmt>();
                s->kind = Stmt::COUNTER;
                expect(TokenKind::LBRACKET, "'['");
                s->name = expect(TokenKind::IDENT, "counter name").text;
                expect(TokenKind::ASSIGN, "'='");
                s->expr = parse_expr();
                expect(TokenKind::RBRACKET, "']'");
                match(TokenKind::SEMI);
                return s;
            }
            if (match_id("List")) {
                auto s = std::make_shared<Stmt>();
                s->kind = Stmt::LIST_DECL;
                expect(TokenKind::LPAREN, "'('");
                s->name = expect(TokenKind::IDENT, "list name").text;
                expect(TokenKind::RPAREN, "')'");
                expect(TokenKind::ASSIGN, "'='");
                expect(TokenKind::LBRACKET, "'['");
                if (!check(TokenKind::RBRACKET)) {
                    s->items.push_back(parse_expr());
                    while (match(TokenKind::COMMA)) s->items.push_back(parse_expr());
                }
                expect(TokenKind::RBRACKET, "']'");
                match(TokenKind::SEMI);
                return s;
            }
            if (match_id("Struct")) {
                auto s = std::make_shared<Stmt>();
                s->kind = Stmt::STRUCT_DECL;
                expect(TokenKind::LBRACKET, "'['");
                s->name = expect(TokenKind::IDENT, "struct name").text;
                expect(TokenKind::RBRACKET, "']'");
                expect(TokenKind::LBRACE, "'{'");
                while (!check(TokenKind::RBRACE) && !check(TokenKind::END)) {
                    ExprPtr k = parse_expr();
                    expect(TokenKind::COLON, "':'");
                    ExprPtr v = parse_expr();
                    s->entries.push_back({k, v});
                    if (!match(TokenKind::COMMA)) match(TokenKind::SEMI);
                }
                expect(TokenKind::RBRACE, "'}'");
                match(TokenKind::SEMI);
                return s;
            }
            throw CompileError("SyntaxErr", "Line " + std::to_string(peek().line) + ": unknown 'new' target '" + peek().text + "'");
        }

        if (match_id("return")) {
            auto s = std::make_shared<Stmt>();
            s->kind = Stmt::RETURN;
            if (match(TokenKind::LBRACKET)) {
                s->expr = parse_expr();
                expect(TokenKind::RBRACKET, "']'");
            } else if (!check(TokenKind::SEMI) && !check(TokenKind::RBRACE)) {
                s->expr = parse_expr();
            }
            match(TokenKind::SEMI);
            return s;
        }

        if (match_id("if")) {
            auto s = std::make_shared<Stmt>();
            s->kind = Stmt::IF;
            expect(TokenKind::LPAREN, "'('");
            s->cond = parse_expr();
            expect(TokenKind::RPAREN, "')'");
            match_id("then");
            s->body = parse_block();
            match(TokenKind::SEMI);
            if (match_id("else")) {
                match_id("then");
                s->else_body = parse_block();
                match(TokenKind::SEMI);
            }
            return s;
        }

        if (match_id("for")) {
            if (match_id("each_item")) {
                auto s = std::make_shared<Stmt>();
                s->kind = Stmt::FOREACH;
                expect(TokenKind::LBRACKET, "'['");
                s->name = expect(TokenKind::IDENT, "counter variable").text;
                expect(TokenKind::RBRACKET, "']'");
                if (!match_id("in")) {
                    throw CompileError("SyntaxErr", "Line " + std::to_string(peek().line) + ": expected 'in'");
                }
                s->container = expect(TokenKind::IDENT, "container name").text;
                match_id("do");
                s->body = parse_block();
                match(TokenKind::SEMI);
                return s;
            }
            auto s = std::make_shared<Stmt>();
            s->kind = Stmt::FOR;
            expect(TokenKind::LPAREN, "'('");
            s->init_stmt = parse_var_decl();
            expect(TokenKind::SEMI, "';'");
            s->cond = parse_expr();
            if (!match(TokenKind::COMMA)) expect(TokenKind::SEMI, "',' or ';'");
            s->step = parse_expr();
            expect(TokenKind::RPAREN, "')'");
            match_id("do");
            s->body = parse_block();
            match(TokenKind::SEMI);
            return s;
        }

        if (match_id("while")) {
            auto s = std::make_shared<Stmt>();
            s->kind = Stmt::WHILE;
            expect(TokenKind::LPAREN, "'('");
            s->cond = parse_expr();
            expect(TokenKind::RPAREN, "')'");
            match_id("do");
            s->body = parse_block();
            match(TokenKind::SEMI);
            return s;
        }

        if (match_id("try")) {
            auto s = std::make_shared<Stmt>();
            s->kind = Stmt::TRY;
            s->name = expect(TokenKind::STR, "try expression string").text;
            expect(TokenKind::LBRACE, "'{'");
            while (match_id("catch")) {
                std::string err_name = expect(TokenKind::IDENT, "error name").text;
                auto cbody = parse_block();
                match(TokenKind::SEMI);
                s->catches.push_back({err_name, std::move(cbody)});
            }
            expect(TokenKind::RBRACE, "'}'");
            match(TokenKind::SEMI);
            return s;
        }

        if (match_id("set")) {
            auto s = std::make_shared<Stmt>();
            s->kind = Stmt::ASSIGN;
            s->name = expect(TokenKind::IDENT, "variable name").text;
            expect(TokenKind::ASSIGN, "'='");
            s->expr = parse_expr();
            match(TokenKind::SEMI);
            return s;
        }

        if (check(TokenKind::IDENT) && peek(1).kind == TokenKind::ASSIGN) {
            auto s = std::make_shared<Stmt>();
            s->kind = Stmt::ASSIGN;
            s->name = advance().text;
            advance();
            s->expr = parse_expr();
            match(TokenKind::SEMI);
            return s;
        }

        auto s = std::make_shared<Stmt>();
        s->kind = Stmt::EXPR;
        s->expr = parse_expr();
        match(TokenKind::SEMI);
        return s;
    }

    ExprPtr parse_or() {
        auto left = parse_and();
        while (check(TokenKind::OP) && peek().text == "||") {
            auto e = std::make_shared<Expr>();
            e->kind = Expr::BINARY;
            e->text = advance().text;
            e->left = left;
            e->right = parse_and();
            left = e;
        }
        return left;
    }
    ExprPtr parse_and() {
        auto left = parse_eq();
        while (check(TokenKind::OP) && peek().text == "&&") {
            auto e = std::make_shared<Expr>();
            e->kind = Expr::BINARY;
            e->text = advance().text;
            e->left = left;
            e->right = parse_eq();
            left = e;
        }
        return left;
    }
    ExprPtr parse_eq() {
        auto left = parse_cmp();
        while (check(TokenKind::OP) && (peek().text == "==" || peek().text == "!=")) {
            auto e = std::make_shared<Expr>();
            e->kind = Expr::BINARY;
            e->text = advance().text;
            e->left = left;
            e->right = parse_cmp();
            left = e;
        }
        return left;
    }
    ExprPtr parse_cmp() {
        auto left = parse_add();
        while (check(TokenKind::OP) && (peek().text == "<" || peek().text == ">" || peek().text == "<=" || peek().text == ">=")) {
            auto e = std::make_shared<Expr>();
            e->kind = Expr::BINARY;
            e->text = advance().text;
            e->left = left;
            e->right = parse_add();
            left = e;
        }
        return left;
    }
    ExprPtr parse_add() {
        auto left = parse_mul();
        while (check(TokenKind::OP) && (peek().text == "+" || peek().text == "-")) {
            auto e = std::make_shared<Expr>();
            e->kind = Expr::BINARY;
            e->text = advance().text;
            e->left = left;
            e->right = parse_mul();
            left = e;
        }
        return left;
    }
    ExprPtr parse_mul() {
        auto left = parse_unary();
        while (check(TokenKind::OP) && (peek().text == "*" || peek().text == "/" || peek().text == "%")) {
            auto e = std::make_shared<Expr>();
            e->kind = Expr::BINARY;
            e->text = advance().text;
            e->left = left;
            e->right = parse_unary();
            left = e;
        }
        return left;
    }
    ExprPtr parse_unary() {
        if (check(TokenKind::OP) && (peek().text == "!" || peek().text == "-" || peek().text == "+")) {
            auto e = std::make_shared<Expr>();
            e->kind = Expr::UNARY;
            e->text = advance().text;
            e->left = parse_unary();
            return e;
        }
        return parse_postfix();
    }
    ExprPtr parse_postfix() {
        auto expr = parse_primary();
        while (true) {
            if (match(TokenKind::DOT)) {
                std::string member = expect(TokenKind::IDENT, "member name").text;
                if (match(TokenKind::LBRACKET)) {
                    auto idx = parse_expr();
                    expect(TokenKind::RBRACKET, "']'");
                    auto e = std::make_shared<Expr>();
                    e->kind = Expr::INDEX;
                    e->left = expr;
                    e->member = member;
                    e->right = idx;
                    expr = e;
                } else if (match(TokenKind::LPAREN)) {
                    auto e = std::make_shared<Expr>();
                    e->kind = Expr::METHOD;
                    e->left = expr;
                    e->member = member;
                    if (!check(TokenKind::RPAREN)) {
                        e->args.push_back(parse_expr());
                        while (match(TokenKind::COMMA)) e->args.push_back(parse_expr());
                    }
                    expect(TokenKind::RPAREN, "')'");
                    expr = e;
                } else {
                    auto e = std::make_shared<Expr>();
                    e->kind = Expr::METHOD;
                    e->left = expr;
                    e->member = member;
                    expr = e;
                }
            } else if (match(TokenKind::LBRACKET)) {
                ExprPtr key;
                if (check(TokenKind::IDENT) && peek(1).kind == TokenKind::RBRACKET) {
                    key = std::make_shared<Expr>();
                    key->kind = Expr::STR;
                    key->text = advance().text;
                } else {
                    key = parse_expr();
                }
                expect(TokenKind::RBRACKET, "']'");
                auto e = std::make_shared<Expr>();
                e->kind = Expr::INDEX;
                e->left = expr;
                e->member = "";
                e->right = key;
                expr = e;
            } else {
                break;
            }
        }
        return expr;
    }

    ExprPtr parse_primary() {
        Token t = peek();
        auto e = std::make_shared<Expr>();
        if (t.kind == TokenKind::INT) { advance(); e->kind = Expr::INT; e->int_val = std::stoll(t.text); return e; }
        if (t.kind == TokenKind::FLOAT) { advance(); e->kind = Expr::FLOAT; e->float_val = std::stod(t.text); return e; }
        if (t.kind == TokenKind::STR) { advance(); e->kind = Expr::STR; e->text = t.text; return e; }
        if (t.kind == TokenKind::HEX) { advance(); e->kind = Expr::HEX; e->text = t.text; return e; }
        if (t.kind == TokenKind::BIN) { advance(); e->kind = Expr::BIN; e->text = t.text; return e; }
        if (t.kind == TokenKind::KW_NULL) { advance(); e->kind = Expr::NULL_LIT; return e; }
        if (t.kind == TokenKind::KW_UNDEFINED) { advance(); e->kind = Expr::UNDEFINED_LIT; return e; }
        if (t.kind == TokenKind::RAW_EVAL_EXPR || t.kind == TokenKind::RAW_ARI) { advance(); e->kind = Expr::RAW_MATH; e->text = t.text; return e; }
        if (t.kind == TokenKind::RAW_FIRST_DER) { advance(); e->kind = Expr::RAW_DER; e->text = t.text; return e; }
        if (t.kind == TokenKind::RAW_INTEGRAL) { advance(); e->kind = Expr::RAW_INTEGRAL; e->text = t.text; return e; }
        if (t.kind == TokenKind::RAW_EQ) { advance(); e->kind = Expr::RAW_EQ; e->text = t.text; return e; }
        if (t.kind == TokenKind::RAW_QEQ) { advance(); e->kind = Expr::RAW_QEQ; e->text = t.text; return e; }
        if (t.kind == TokenKind::RAW_PEQ) { advance(); e->kind = Expr::RAW_PEQ; e->text = t.text; return e; }
        if (match(TokenKind::LPAREN)) {
            auto inner = parse_expr();
            expect(TokenKind::RPAREN, "')'");
            return inner;
        }
        if (match(TokenKind::LBRACKET)) {
            expect(TokenKind::LPAREN, "'(' inside comparison bracket");
            std::string name;
            while (!check(TokenKind::RPAREN) && !check(TokenKind::END)) {
                if (!name.empty()) name += "_";
                name += expect(TokenKind::IDENT, "comparison word").text;
            }
            expect(TokenKind::RPAREN, "')'");
            expect(TokenKind::LPAREN, "'(' for comparison args");
            e->kind = Expr::CALL;
            e->text = name;
            if (!check(TokenKind::RPAREN)) {
                e->args.push_back(parse_expr());
                while (match(TokenKind::COMMA)) e->args.push_back(parse_expr());
            }
            expect(TokenKind::RPAREN, "')'");
            expect(TokenKind::RBRACKET, "']'");
            return e;
        }
        if (t.kind == TokenKind::IDENT) {
            advance();
            if (t.text == "true") { e->kind = Expr::BOOL; e->bool_val = true; return e; }
            if (t.text == "false") { e->kind = Expr::BOOL; e->bool_val = false; return e; }
            if (t.text == "var" && match(TokenKind::LPAREN)) {
                e->kind = Expr::ID;
                e->text = expect(TokenKind::IDENT, "variable name").text;
                expect(TokenKind::RPAREN, "')'");
                return e;
            }
            if (t.text == "vi") {
                if (match(TokenKind::LPAREN)) {
                    e->kind = Expr::VI;
                    e->text = expect(TokenKind::STR, "vi string").text;
                    expect(TokenKind::RPAREN, "')'");
                    return e;
                }
                if (check(TokenKind::STR)) {
                    e->kind = Expr::VI;
                    e->text = advance().text;
                    return e;
                }
            }
            if (match(TokenKind::LPAREN)) {
                e->kind = Expr::CALL;
                e->text = t.text;
                if (!check(TokenKind::RPAREN)) {
                    e->args.push_back(parse_expr());
                    while (match(TokenKind::COMMA)) e->args.push_back(parse_expr());
                }
                expect(TokenKind::RPAREN, "')'");
                return e;
            }
            e->kind = Expr::ID;
            e->text = t.text;
            return e;
        }
        throw CompileError("SyntaxErr", "Line " + std::to_string(t.line) + ": unexpected token '" + t.text + "'");
    }
};

} // namespace cslc
