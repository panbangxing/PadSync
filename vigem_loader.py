# vigem_loader.py
# -*- coding: utf-8 -*-
"""
在导入 vgamepad 之前调用 ensure_vigem()，确保 ViGEmClient.dll 可被找到/预加载。
默认会在以下位置按顺序尝试：
  - 程序目录下的 dlls\{x64|x86}\ViGEmClient.dll
  - 程序目录下的 dlls\ViGEmClient.dll
  - 程序目录（仅以防你直接放在根目录）
  - 环境变量 PADSYNC_VIGEM_DIR 指定的目录（若存在）
你也可以显示传参 ensure_vigem(r"path\to\dlls")
"""
from __future__ import annotations
import os, sys, ctypes, platform
from pathlib import Path
from typing import Optional, List

DLL_NAME = "ViGEmClient.dll"

def _arch_folder() -> str:
    return "x64" if platform.architecture()[0] == "64bit" else "x86"

def _unique(paths: List[Path]) -> List[Path]:
    seen = set(); out: List[Path] = []
    for p in paths:
        try: rp = p.resolve()
        except Exception: rp = p
        s = str(rp)
        if s not in seen:
            seen.add(s); out.append(rp)
    return out

def _candidate_dirs(specified_dir: Optional[str|Path]) -> List[Path]:
    cands: List[Path] = []
    if specified_dir: cands.append(Path(specified_dir))
    env_dir = os.environ.get("PADSYNC_VIGEM_DIR")
    if env_dir: cands.append(Path(env_dir))
    exe_dir = Path(sys.executable).resolve().parent
    cands += [exe_dir / "dlls" / _arch_folder(), exe_dir / "dlls", exe_dir]
    try:
        script_dir = Path(__file__).resolve().parent
        proj_root = script_dir
        cands += [proj_root / "dlls" / _arch_folder(), proj_root / "dlls", proj_root]
    except Exception:
        pass
    return _unique(cands)

def _add_search_dir(p: Path) -> None:
    if not p.exists(): return
    add = getattr(os, "add_dll_directory", None)
    if add: add(str(p))
    else: ctypes.windll.kernel32.SetDllDirectoryW(ctypes.c_wchar_p(str(p)))

def _preload(fullpath: Path) -> bool:
    try:
        ctypes.WinDLL(str(fullpath))
        return True
    except OSError:
        return False

def ensure_vigem(specified_dir: Optional[str|Path] = None, dll_name: str = DLL_NAME) -> bool:
    if platform.system().lower() != "windows":
        return False
    GetModuleHandleW = ctypes.windll.kernel32.GetModuleHandleW
    GetModuleHandleW.argtypes = [ctypes.c_wchar_p]; GetModuleHandleW.restype = ctypes.c_void_p
    if GetModuleHandleW(dll_name):
        return True
    for base in _candidate_dirs(specified_dir):
        if not base.exists(): continue
        _add_search_dir(base)
        full = base / dll_name
        if full.exists() and _preload(full): return True
    try:
        ctypes.WinDLL(dll_name)
        return True
    except OSError:
        return False
