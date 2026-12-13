"""Platform, runtime, and model selection helpers for Plan Bee."""

from __future__ import annotations

import glob
import os
import platform
import shutil
import subprocess
import sys
from pathlib import Path

HERE = os.path.dirname(os.path.abspath(__file__))
KIT = os.path.dirname(HERE)
IS_WIN = os.name == "nt"
IS_MAC = sys.platform == "darwin"
IS_LINUX = sys.platform.startswith("linux")


def _arch() -> str:
    m = platform.machine().lower()
    if m in ("arm64", "aarch64"):
        return "arm64"
    return "x64"


def find_llama() -> str:
    arch = _arch()
    if IS_WIN:
        builds = ["windows-x64"]
        exe = "llama-server.exe"
    elif IS_MAC:
        builds = [f"macos-{arch}", "macos-arm64", "macos-x64"]
        exe = "llama-server"
    else:
        builds = [f"linux-{arch}", "linux-x64", "linux-arm64"]
        exe = "llama-server"

    for build in builds:
        candidates = sorted(
            glob.glob(os.path.join(KIT, "apps", "llm", "llama.cpp", build, "*", exe))
        )
        direct = os.path.join(KIT, "apps", "llm", "llama.cpp", build, exe)
        if os.path.isfile(direct):
            candidates.append(direct)
        if candidates:
            return candidates[-1]

    on_path = shutil.which("llama-server")
    if on_path:
        return on_path
    raise ValueError(
        "Assistant runtime (llama-server) not found. Run scripts/download_runtimes.py "
        "or install llama.cpp, or open START-HERE.html for direct access to the guides."
    )


def find_kiwix() -> str | None:
    arch = _arch()
    if IS_WIN:
        cands = [os.path.join(KIT, "apps", "kiwix", "windows-x86_64", "kiwix-serve.exe")]
    elif IS_MAC:
        cands = [
            os.path.join(KIT, "apps", "kiwix", f"macos-{arch}", "kiwix-serve"),
            os.path.join(KIT, "apps", "kiwix", "macos-arm64", "kiwix-serve"),
            os.path.join(KIT, "apps", "kiwix", "macos-x86_64", "kiwix-serve"),
        ]
    else:
        linux_arch = "aarch64" if arch == "arm64" else "x86_64"
        cands = [
            os.path.join(KIT, "apps", "kiwix", f"linux-{linux_arch}", "kiwix-serve"),
            os.path.join(KIT, "apps", "kiwix", f"linux-{arch}", "kiwix-serve"),
        ]
    for c in cands:
        if os.path.isfile(c):
            return c
    return shutil.which("kiwix-serve")


def find_kitmap() -> str | None:
    arch = "arm64" if _arch() == "arm64" else "amd64"
    if IS_WIN:
        names = ["kitmap-windows-amd64.exe", "kitmap.exe"]
    elif IS_MAC:
        names = [f"kitmap-darwin-{arch}", "kitmap-darwin-arm64", "kitmap-darwin-amd64", "kitmap"]
    else:
        names = [f"kitmap-linux-{arch}", "kitmap-linux-amd64", "kitmap-linux-arm64", "kitmap"]
    for name in names:
        p = os.path.join(KIT, "apps", "maps", name)
        if os.path.isfile(p):
            return p
    return shutil.which("kitmap")


def ram_gb() -> int:
    try:
        if IS_MAC:
            try:
                return (
                    os.sysconf("SC_PAGE_SIZE")
                    * os.sysconf("SC_PHYS_PAGES")
                    // (1 << 30)
                )
            except (ValueError, OSError):
                return int(
                    subprocess.check_output(["/usr/sbin/sysctl", "-n", "hw.memsize"])
                ) // (1 << 30)
        if IS_WIN:
            import ctypes

            class MS(ctypes.Structure):
                _fields_ = [
                    ("dwLength", ctypes.c_ulong),
                    ("dwMemoryLoad", ctypes.c_ulong),
                    ("ullTotalPhys", ctypes.c_ulonglong),
                    ("ullAvailPhys", ctypes.c_ulonglong),
                    ("ullTotalPageFile", ctypes.c_ulonglong),
                    ("ullAvailPageFile", ctypes.c_ulonglong),
                    ("ullTotalVirtual", ctypes.c_ulonglong),
                    ("ullAvailVirtual", ctypes.c_ulonglong),
                    ("sullAvailExtendedVirtual", ctypes.c_ulonglong),
                ]

            m = MS()
            m.dwLength = ctypes.sizeof(MS)
            if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m)):
                return 16
            return m.ullTotalPhys // (1 << 30)
        return os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") // (1 << 30)
    except (AttributeError, OSError, ValueError, subprocess.SubprocessError):
        return 16


def _split_complete(path: str) -> bool:
    """For split GGUFs (e.g. -00001-of-00002.gguf), verify every shard exists."""
    import re

    m = re.search(r"-00001-of-(\d{5})\.gguf$", path)
    if not m:
        return True
    total = int(m.group(1))
    return all(
        os.path.isfile(
            path[: m.start()] + f"-{i:05d}-of-{total:05d}.gguf"
        )
        for i in range(1, total + 1)
    )


def read_models(ram: int, want: str = "main"):
    models = []
    for line in (Path(HERE) / "models.conf").read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        mid, f, label, minram, role, *extra = [x.strip() for x in line.split("|")]
        path = os.path.join(KIT, "models", f)
        if os.path.isfile(path) and _split_complete(path):
            models.append(
                {
                    "id": mid,
                    "path": path,
                    "label": label,
                    "minram": int(minram),
                    "role": role,
                    "extra": extra[0] if extra else "",
                }
            )
    fits = [m for m in models if m["minram"] <= ram]
    default = (
        next((m for m in fits if m["role"] == want), None)
        or next((m for m in fits if m["role"] == "light"), None)
        or (fits[0] if fits else None)
    )
    return fits, default


def write_config(models, default, run):
    with open(os.path.join(run, "models.ini"), "w", encoding="utf-8") as fh:
        fh.write("version = 1\n\n[*]\njinja = true\nparallel = 1\noffline = true\n\n")
        for m in models:
            fh.write(f"[{m['id']}]\nmodel = {m['path']}\n")
            for kv in filter(None, [x.strip() for x in m["extra"].split(";")]):
                k, _, v = kv.partition("=")
                fh.write(
                    f"{k.strip()} = {v.strip().replace('{MODELS}', os.path.join(KIT, 'models'))}\n"
                )
            if m is default:
                fh.write("load-on-startup = true\n")
            fh.write("\n")
