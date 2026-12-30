// C slash (C/) Native C++17 Compiler Driver (`cslc`)
// Compiles .csl source files into standalone native executables via g++ using src/cpp/lib/*.hpp.
//
// Usage:
//   cslc <program.csl> [-o output.exe] [--run] [--emit-cpp out.cpp] [--cxx g++]

#include "frontend/codegen.hpp"
#include "frontend/lexer.hpp"
#include "frontend/parser.hpp"

#include <cstdlib>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <sstream>
#include <string>
#include <vector>

namespace fs = std::filesystem;

static std::string read_file_utf8(const fs::path& p) {
    std::ifstream ifs(p, std::ios::binary);
    if (!ifs) throw cslc::CompileError("FileNotFoundErr", "Cannot open file: " + p.string());
    std::ostringstream oss;
    oss << ifs.rdbuf();
    return oss.str();
}

static fs::path find_lib_dir(const char* argv0) {
    fs::path exe = fs::absolute(fs::path(argv0));
    std::vector<fs::path> candidates = {
        exe.parent_path().parent_path() / "src" / "cpp" / "lib",
        exe.parent_path() / "lib",
        fs::current_path() / "src" / "cpp" / "lib",
    };
    for (const auto& c : candidates) {
        if (fs::exists(c / "csl_runtime.hpp")) {
            return fs::weakly_canonical(c);
        }
    }
    return fs::current_path() / "src" / "cpp" / "lib";
}

static std::string shell_quote(const std::string& s) {
    return "\"" + s + "\"";
}

int main(int argc, char** argv) {
    if (argc < 2) {
        std::cout << "C slash (C/) Native C++17 Compiler (cslc)\n"
                  << "Usage: cslc <program.csl> [-o output.exe] [--run] [--emit-cpp out.cpp] [--cxx g++]\n";
        return 1;
    }

    fs::path input_path;
    fs::path output_path;
    fs::path emit_cpp_path;
    std::string cxx = "g++";
    bool run_after = false;

    for (int i = 1; i < argc; ++i) {
        std::string arg = argv[i];
        if (arg == "-o" && i + 1 < argc) {
            output_path = argv[++i];
        } else if (arg == "--emit-cpp" && i + 1 < argc) {
            emit_cpp_path = argv[++i];
        } else if (arg == "--cxx" && i + 1 < argc) {
            cxx = argv[++i];
        } else if (arg == "--run") {
            run_after = true;
        } else if (arg == "-h" || arg == "--help") {
            std::cout << "Usage: cslc <program.csl> [-o output.exe] [--run] [--emit-cpp out.cpp] [--cxx g++]\n";
            return 0;
        } else if (input_path.empty()) {
            input_path = arg;
        } else {
            std::cerr << "cslc: unknown argument: " << arg << std::endl;
            return 1;
        }
    }

    if (input_path.empty() || !fs::is_regular_file(input_path)) {
        std::cerr << "cslc: error: file not found: " << input_path << std::endl;
        return 1;
    }

    try {
        std::string src = read_file_utf8(input_path);
        auto tokens = cslc::tokenize(src);
        auto ast = cslc::Parser(std::move(tokens)).parse_program();
        cslc::CodeGen codegen(fs::absolute(input_path).parent_path());
        std::string cpp_code = codegen.generate(ast);

        if (!emit_cpp_path.empty()) {
            if (emit_cpp_path.has_parent_path()) fs::create_directories(emit_cpp_path.parent_path());
            std::ofstream ofs(emit_cpp_path, std::ios::binary | std::ios::trunc);
            ofs << cpp_code;
            if (output_path.empty() && !run_after) {
                return 0;
            }
        }

        fs::path tmp_dir = fs::temp_directory_path() / "cslc_build";
        fs::create_directories(tmp_dir);
        fs::path cpp_file = emit_cpp_path.empty()
            ? (tmp_dir / (input_path.stem().string() + ".cpp"))
            : fs::absolute(emit_cpp_path);
        if (emit_cpp_path.empty()) {
            std::ofstream ofs(cpp_file, std::ios::binary | std::ios::trunc);
            ofs << cpp_code;
        }

        bool temp_exe = output_path.empty();
        if (temp_exe) {
#ifdef _WIN32
            output_path = tmp_dir / (input_path.stem().string() + ".exe");
#else
            output_path = tmp_dir / input_path.stem().string();
#endif
        } else {
            output_path = fs::absolute(output_path);
            if (output_path.has_parent_path()) fs::create_directories(output_path.parent_path());
        }

        fs::path lib_dir = find_lib_dir(argv[0]);
        std::ostringstream cmd;
#ifdef _WIN32
        cmd << "cmd /S /C \"";
#endif
        cmd << cxx << " -std=c++17 -O2 -finput-charset=UTF-8 -fexec-charset=UTF-8 "
            << "-I" << shell_quote(lib_dir.string()) << " "
            << shell_quote(cpp_file.string()) << " -o " << shell_quote(output_path.string());
#ifdef _WIN32
        if (codegen.uses_gui) {
            cmd << " -lgdi32 -luser32";
        }
        cmd << "\"";
#endif

        int rc = std::system(cmd.str().c_str());
        if (rc != 0) {
            std::cerr << "cslc: error: native C++ compilation failed (exit " << rc << ")" << std::endl;
            return 1;
        }

        if (run_after) {
            std::string run_cmd;
#ifdef _WIN32
            run_cmd = "cmd /S /C \"" + shell_quote(output_path.string()) + "\"";
#else
            run_cmd = shell_quote(output_path.string());
#endif
            int run_rc = std::system(run_cmd.c_str());
            if (temp_exe) {
                std::error_code ec;
                fs::remove(output_path, ec);
                if (emit_cpp_path.empty()) fs::remove(cpp_file, ec);
            }
            return run_rc;
        }

        if (emit_cpp_path.empty()) {
            std::error_code ec;
            fs::remove(cpp_file, ec);
        }
        std::cout << "Compiled: " << output_path.string() << std::endl;
        return 0;
    } catch (const cslc::CompileError& err) {
        std::cerr << "cslc: " << err.err_type << ": " << err.what() << std::endl;
        return 1;
    } catch (const std::exception& ex) {
        std::cerr << "cslc: error: " << ex.what() << std::endl;
        return 1;
    }
}
