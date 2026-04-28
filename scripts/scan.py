#!/usr/bin/env python3
"""
local-dev-env/scan.py
自动探测本机开发环境：语言/运行时版本、版本管理工具及版本列表。
输出 JSON 到 stdout，供 AI 读取并写入环境记录。

支持: macOS / Linux
"""

import json
import os
import subprocess
import re
import sys
import glob
from pathlib import Path

IS_MAC = sys.platform == "darwin"

def run(cmd, timeout=10):
    try:
        r = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=timeout)
        return r.stdout.strip(), r.returncode == 0
    except Exception:
        return "", False

def run_json(cmd, timeout=15):
    """运行命令并解析 JSON 输出"""
    out, ok = run(cmd, timeout)
    if ok and out:
        try:
            return json.loads(out)
        except json.JSONDecodeError:
            return None
    return None


# ─── Java ─────────────────────────────────────────────────────────────

def scan_java():
    items = []

    # macOS: /usr/libexec/java_home -V 最可靠
    if IS_MAC:
        out, _ = run("/usr/libexec/java_home -V 2>&1")
        for line in out.splitlines():
            # 格式:    25.0.2 (arm64) "Oracle Corporation" - "OpenJDK 25.0.2" /Users/.../Contents/Home
            m = re.match(r'\s*([\d._]+)\s+\([^)]+\)\s+"([^"]+)"\s+-\s+"([^"]+)"\s+(.+)', line)
            if m:
                version, vendor, full_name, home = m.groups()
                items.append({
                    "version": version,
                    "vendor": vendor,
                    "fullName": full_name,
                    "home": home,
                })
    else:
        # Linux: 从 update-alternatives 或手动扫描
        out, _ = run("update-alternatives --list java 2>/dev/null")
        for line in out.splitlines():
            line = line.strip()
            if line:
                ver, _ = run(f'"{line}" -version 2>&1')
                items.append({"version": "unknown", "home": str(Path(line).parent.parent), "raw": ver[:80]})

    # JAVA_HOME
    java_home = os.environ.get("JAVA_HOME", "")

    # Maven / Gradle
    maven_ver, _ = run("mvn -version 2>&1")
    gradle_ver, _ = run("gradle --version 2>&1")

    # SDKMAN — 仅当有实际候选版本时才算已安装（排除空壳目录）
    sdkman_init = str(Path.home() / ".sdkman/bin/sdkman-init.sh")
    sdkman_dir = Path.home() / ".sdkman"
    has_sdkman = False
    sdkman_java = []
    if sdkman_dir.exists():
        # 检查是否有实际安装的候选版本
        candidates_dir = sdkman_dir / "candidates"
        if candidates_dir.exists() and any(candidates_dir.iterdir()):
            has_sdkman = True
            if Path(sdkman_init).exists():
                out, _ = run(f'bash -c "source {sdkman_init} && sdk list java 2>&1" | head -40')
                for line in out.splitlines():
                    m = re.match(r'\s*\|\s*([\d.]+-\w+)\s*\|\s*installed\s*\|', line)
                    if m:
                        sdkman_java.append(m.group(1))

    # jEnv
    has_jenv = bool(run("which jenv 2>/dev/null")[0])

    return {
        "java": items,
        "JAVA_HOME": java_home,
        "maven": maven_ver[:300],
        "gradle": gradle_ver[:300],
        "versionManagers": {
            "sdkman": {"installed": has_sdkman, "candidates": sdkman_java},
            "jenv": {"installed": has_jenv},
        },
    }


# ─── Node.js ──────────────────────────────────────────────────────────

def scan_node():
    items = []

    # nvm
    nvm_dir = os.environ.get("NVM_DIR") or str(Path.home() / ".nvm")
    nvm_sh = Path(nvm_dir) / "nvm.sh"
    has_nvm = nvm_sh.exists()
    if has_nvm:
        out, _ = run(f'bash -c "source {nvm_sh} && nvm list --no-colors 2>/dev/null"')
        default_ver = ""
        for line in out.splitlines():
            line = line.strip()
            is_default = line.startswith("*")
            line = line.lstrip("* ").strip()
            m = re.match(r'(v[\d.]+)', line)
            if m:
                ver = m.group(1)
                if is_default:
                    default_ver = ver
                path, _ = run(f'bash -c "source {nvm_sh} && nvm which {ver} 2>/dev/null"')
                items.append({"type": "nvm", "version": ver, "default": is_default, "path": path})

    # fnm
    fnm_dir = Path.home() / ".fnm"
    has_fnm = fnm_dir.exists()
    if has_fnm:
        fnm_bin = str(fnm_dir / "bin/fnm")
        out, _ = run(f'{fnm_bin} list 2>/dev/null')
        for line in out.splitlines():
            m = re.search(r'v([\d.]+)', line)
            if m:
                ver = "v" + m.group(1)
                is_default = "default" in line.lower()
                path, _ = run(f'{fnm_bin} which {ver} 2>/dev/null')
                items.append({"type": "fnm", "version": ver, "default": is_default, "path": path})

    # Homebrew / 系统
    brew_node, _ = run("brew --prefix node 2>/dev/null")
    if brew_node:
        ver, _ = run(f'{brew_node}/bin/node --version 2>&1')
        items.append({"type": "brew", "path": f"{brew_node}/bin/node", "version": ver or ""})

    # npm / pnpm / yarn / bun
    npm_ver, _ = run("npm --version 2>&1")
    pnpm_ver, _ = run("pnpm --version 2>&1")
    yarn_ver, _ = run("yarn --version 2>&1")
    bun_ver, _ = run("bun --version 2>&1")

    return {
        "node": items,
        "npm": npm_ver if "not found" not in npm_ver else "",
        "pnpm": pnpm_ver if "not found" not in pnpm_ver else "",
        "yarn": yarn_ver if "not found" not in yarn_ver else "",
        "bun": bun_ver if "not found" not in bun_ver else "",
        "versionManagers": {
            "nvm": {"installed": has_nvm, "dir": nvm_dir},
            "fnm": {"installed": has_fnm, "dir": str(fnm_dir)},
        },
    }


# ─── Python ───────────────────────────────────────────────────────────

def scan_python():
    items = []

    # pyenv
    pyenv_root = os.environ.get("PYENV_ROOT") or str(Path.home() / ".pyenv")
    has_pyenv = Path(pyenv_root).exists()
    if has_pyenv:
        ver_str, _ = run(f"{pyenv_root}/bin/pyenv versions --bare 2>/dev/null")
        for line in ver_str.splitlines():
            ver = line.strip()
            if ver:
                full_path, _ = run(f"{pyenv_root}/bin/pyenv prefix {ver} 2>/dev/null")
                items.append({"type": "pyenv", "version": ver, "path": full_path})

    # conda — 搜索 PATH + 常见安装路径
    conda_exe = ""
    conda_candidates = [
        # PATH
        run("which conda 2>/dev/null")[0],
        # 常见安装位置
        *glob.glob(str(Path.home() / "anaconda3" / "bin" / "conda")),
        *glob.glob(str(Path.home() / "miniconda3" / "bin" / "conda")),
        *glob.glob(str(Path.home() / "miniforge3" / "bin" / "conda")),
        *glob.glob(str(Path.home() / "mambaforge" / "bin" / "conda")),
        *glob.glob("/opt/homebrew/anaconda3/bin/conda"),
        *glob.glob("/opt/homebrew/miniconda3/bin/conda"),
        *glob.glob("/opt/homebrew/miniforge3/bin/conda"),
        *glob.glob("/usr/local/anaconda3/bin/conda"),
        *glob.glob("/usr/local/miniconda3/bin/conda"),
        *glob.glob("/opt/anaconda3/bin/conda"),
        *glob.glob("/opt/miniconda3/bin/conda"),
        *glob.glob("/opt/miniforge3/bin/conda"),
    ]
    for c in conda_candidates:
        if c and Path(c).is_file():
            conda_exe = c
            break
    has_conda = bool(conda_exe)
    if has_conda:
        ver, _ = run(f'"{conda_exe}" --version 2>&1')
        envs, _ = run(f'"{conda_exe}" env list 2>/dev/null')
        items.append({"type": "conda", "version": ver, "exe": conda_exe, "envs": envs[:500]})

    # 系统 / Homebrew
    for py in ["/usr/bin/python3", "/usr/local/bin/python3"]:
        if Path(py).exists():
            ver, _ = run(f'{py} --version 2>&1')
            items.append({"type": "system", "path": py, "version": ver or ""})

    brew_python, _ = run("brew --prefix python@3 2>/dev/null")
    if brew_python:
        ver, _ = run(f'{brew_python}/bin/python3 --version 2>&1')
        items.append({"type": "brew", "path": f"{brew_python}/bin/python3", "version": ver or ""})

    # pip / pipenv / poetry / uv
    pip_ver, _ = run("pip3 --version 2>&1")
    poetry_ver, _ = run("poetry --version 2>&1")
    uv_ver, _ = run("uv --version 2>&1")

    return {
        "python": items,
        "pip": pip_ver[:80] if "not found" not in pip_ver else "",
        "poetry": poetry_ver[:80] if "not found" not in poetry_ver else "",
        "uv": uv_ver[:80] if "not found" not in uv_ver else "",
        "versionManagers": {
            "pyenv": {"installed": has_pyenv, "root": pyenv_root},
            "conda": {"installed": has_conda, "exe": conda_exe},
        },
    }


# ─── Flutter (FVM) ────────────────────────────────────────────────────

def scan_flutter():
    items = []

    # FVM — 优先用 fvm api list（JSON 格式，最可靠）
    fvm_api = run_json("fvm api list 2>/dev/null")
    has_fvm = fvm_api is not None
    if fvm_api and "versions" in fvm_api:
        for v in fvm_api["versions"]:
            items.append({
                "type": "fvm",
                "name": v.get("name", ""),
                "channel": v.get("releaseFromChannel") or "",
                "flutterSdkVersion": v.get("flutterSdkVersion", ""),
                "dartSdkVersion": v.get("dartSdkVersion", ""),
                "directory": v.get("directory", ""),
                "flutterExec": v.get("flutterExec", ""),
                "dartExec": v.get("dartExec", ""),
                "isSetup": v.get("isSetup", False),
            })

    # FVM 全局默认
    fvm_context = run_json("fvm api context 2>/dev/null")
    fvm_global = ""
    fvm_dir = ""
    if fvm_context and "context" in fvm_context:
        fvm_dir = fvm_context["context"].get("fvmDir", "")
        fvm_global = fvm_context["context"].get("globalCacheLink", "")

    # 非 FVM 的 Flutter 安装
    flutter_in_path, _ = run("which flutter 2>/dev/null")
    if flutter_in_path and "fvm" not in flutter_in_path:
        ver, _ = run("flutter --version 2>&1")
        first_line = ver.splitlines()[0] if ver else ""
        items.append({"type": "path", "path": flutter_in_path, "version": first_line[:80]})

    # Dart
    dart_in_path, _ = run("which dart 2>/dev/null")
    dart_ver = ""
    if dart_in_path:
        dart_ver, _ = run("dart --version 2>&1")

    return {
        "flutter": items,
        "dart": {"path": dart_in_path, "version": dart_ver[:80]},
        "versionManagers": {
            "fvm": {
                "installed": has_fvm,
                "fvmDir": fvm_dir,
                "globalLink": fvm_global,
            },
        },
    }


# ─── Go ───────────────────────────────────────────────────────────────

def scan_go():
    items = []
    goroot = os.environ.get("GOROOT", "")

    go_cmd, _ = run("which go 2>/dev/null")
    if go_cmd:
        ver, _ = run(f'{go_cmd} version 2>&1')
        items.append({"type": "path", "path": go_cmd, "version": ver, "GOROOT": goroot})

    # goenv
    goenv_dir = Path.home() / ".goenv"
    has_goenv = goenv_dir.exists()
    if has_goenv:
        out, _ = run(f"{goenv_dir}/bin/goenv versions --bare 2>/dev/null")
        for line in out.splitlines():
            ver = line.strip()
            if ver:
                items.append({"type": "goenv", "version": ver})

    return {
        "go": items,
        "versionManagers": {
            "goenv": {"installed": has_goenv, "dir": str(goenv_dir)},
        },
    }


# ─── Rust ──────────────────────────────────────────────────────────────

def scan_rust():
    items = []
    rustup, _ = run("which rustup 2>/dev/null")
    has_rustup = bool(rustup)
    if has_rustup:
        rustc_ver, _ = run("rustc --version 2>&1")
        cargo_ver, _ = run("cargo --version 2>&1")
        toolchains, _ = run("rustup show 2>/dev/null")
        items.append({
            "rustc": rustc_ver,
            "cargo": cargo_ver,
            "toolchains": toolchains[:500],
        })
    return {
        "rust": items,
        "versionManagers": {
            "rustup": {"installed": has_rustup},
        },
    }


# ─── 通用工具 ─────────────────────────────────────────────────────────

def scan_utils():
    git_ver, _ = run("git --version 2>&1")
    docker_ver, _ = run("docker --version 2>&1")
    brew_ver, _ = run("brew --version 2>&1")
    return {
        "git": git_ver[:80],
        "docker": docker_ver[:80] if "not found" not in docker_ver else "",
        "homebrew": brew_ver[:80] if "not found" not in brew_ver else "",
    }


# ─── 手动配置 ────────────────────────────────────────────────────────

SCRIPT_DIR = Path(__file__).resolve().parent
SKILL_DIR = SCRIPT_DIR.parent
CONFIG_PATH = SKILL_DIR / "config.json"


def load_manual():
    """读取 skill 目录内的 config.json，该文件不会被 scan.py 覆盖"""
    if CONFIG_PATH.exists():
        try:
            return json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            return {}
    return {}


def merge_manual(auto_result, manual):
    """将手动配置合并到自动扫描结果中
    - 手动条目追加到对应列表，标记 source=manual
    - customTools 直接附加
    """
    if not manual:
        return auto_result

    # 合并列表型字段
    for lang in ["java", "python", "node", "flutter", "go", "rust"]:
        auto_list = auto_result.get(lang, {}).get(lang, [])
        manual_list = manual.get(lang, {}).get(lang, [])
        for item in manual_list:
            item = dict(item)
            item["source"] = "manual"
            auto_list.append(item)

    # 合并 versionManagers
    for lang in ["java", "python", "node", "flutter", "go", "rust"]:
        auto_vm = auto_result.get(lang, {}).get("versionManagers", {})
        manual_vm = manual.get(lang, {}).get("versionManagers", {})
        for k, v in manual_vm.items():
            if k not in auto_vm:
                auto_vm[k] = v

    # 自定义工具
    if "customTools" in manual:
        auto_result["customTools"] = manual["customTools"]

    return auto_result


# ─── Main ─────────────────────────────────────────────────────────────

def main():
    auto = {
        "hostname": os.uname().nodename,
        "platform": sys.platform,
        "java": scan_java(),
        "python": scan_python(),
        "node": scan_node(),
        "flutter": scan_flutter(),
        "go": scan_go(),
        "rust": scan_rust(),
        "utils": scan_utils(),
    }

    manual = load_manual()
    result = merge_manual(auto, manual)
    print(json.dumps(result, ensure_ascii=False, indent=2))

if __name__ == "__main__":
    main()