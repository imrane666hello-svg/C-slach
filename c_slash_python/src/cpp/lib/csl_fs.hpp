#pragma once
// C slash (C/) Native C++17 Standard Library — filesystem/

#include "csl_runtime.hpp"

#include <filesystem>
#include <fstream>
#include <sstream>
#include <string>

namespace csl::fs {

struct FileHandle {
    std::filesystem::path path;
    explicit FileHandle(const std::string& p) : path(p) {}

    CSLValue content() const {
        if (!std::filesystem::exists(path)) {
            throw CSLError("FileNotFoundErr", "File not found: " + path.string());
        }
        std::ifstream ifs(path, std::ios::binary);
        std::ostringstream oss;
        oss << ifs.rdbuf();
        return CSLValue(oss.str());
    }

    CSLValue write(const std::string& text) const {
        if (path.has_parent_path()) {
            std::filesystem::create_directories(path.parent_path());
        }
        std::ofstream ofs(path, std::ios::binary | std::ios::trunc);
        ofs << text;
        return CSLValue::make_undefined();
    }

    CSLValue append(const std::string& text) const {
        if (path.has_parent_path()) {
            std::filesystem::create_directories(path.parent_path());
        }
        std::ofstream ofs(path, std::ios::binary | std::ios::app);
        ofs << text;
        return CSLValue::make_undefined();
    }

    CSLValue exists() const {
        return CSLValue(std::filesystem::exists(path));
    }

    CSLValue remove() const {
        if (std::filesystem::exists(path)) {
            return CSLValue(std::filesystem::remove(path));
        }
        return CSLValue(false);
    }
};

inline FileHandle get(const std::string& path) {
    return FileHandle(path);
}

} // namespace csl::fs
