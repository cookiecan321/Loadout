"""Win32 底层能力封装：ShellExecute 提权启动、参数解析、进程结束、开机自启。

所有跨进程调用都做了异常保护，失败只返回 (False, 原因)，绝不抛出未捕获异常。
"""

from __future__ import annotations

import ctypes
import os
import subprocess
import sys
import winreg
from ctypes import wintypes

# ---------------------------------------------------------------- Win32 绑定

user32 = ctypes.WinDLL("user32", use_last_error=True)
shell32 = ctypes.WinDLL("shell32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

ERROR_CANCELLED = 1223  # 用户在 UAC 弹窗点了「否」

_ShellExecuteW = shell32.ShellExecuteW
_ShellExecuteW.restype = ctypes.c_void_p
_ShellExecuteW.argtypes = [
    wintypes.HWND,
    wintypes.LPCWSTR,
    wintypes.LPCWSTR,
    wintypes.LPCWSTR,
    wintypes.LPCWSTR,
    ctypes.c_int,
]

_CommandLineToArgvW = shell32.CommandLineToArgvW
_CommandLineToArgvW.restype = ctypes.POINTER(wintypes.LPWSTR)
_CommandLineToArgvW.argtypes = [wintypes.LPCWSTR, ctypes.POINTER(ctypes.c_int)]

kernel32.LocalFree.restype = ctypes.c_void_p
kernel32.LocalFree.argtypes = [wintypes.HLOCAL]

_OpenProcess = kernel32.OpenProcess
_OpenProcess.restype = wintypes.HANDLE
_OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]

_TerminateProcess = kernel32.TerminateProcess
_TerminateProcess.restype = wintypes.BOOL
_TerminateProcess.argtypes = [wintypes.HANDLE, wintypes.UINT]

_CloseHandle = kernel32.CloseHandle
_CloseHandle.argtypes = [wintypes.HANDLE]

PROCESS_TERMINATE = 0x0001

SW_SHOWNORMAL = 1


# ---------------------------------------------------------------- 基础工具


def split_args(raw: str) -> list[str]:
    """按 Windows 命令行规则拆分参数，正确处理带空格和引号的路径。"""
    raw = (raw or "").strip()
    if not raw:
        return []
    argc = ctypes.c_int(0)
    try:
        argv = _CommandLineToArgvW(raw, ctypes.byref(argc))
    except OSError:
        argv = None
    if not argv:
        return raw.split()
    try:
        return [argv[i] for i in range(argc.value)]
    finally:
        kernel32.LocalFree(argv)


def is_url(target: str) -> bool:
    """判断是否为 URL 协议（如 steam://rungameid/123）。"""
    t = (target or "").strip()
    if "://" not in t:
        return False
    scheme = t.split("://", 1)[0]
    return bool(scheme) and scheme.isascii() and all(
        c.isalnum() or c in "+-." for c in scheme
    )


def shell_execute(
    target: str,
    params: str = "",
    cwd: str = "",
    verb: str = "open",
) -> tuple[bool, str]:
    """调用 ShellExecuteW 打开目标（verb='runas' 即以管理员身份启动）。"""
    err = ctypes.get_last_error()
    ctypes.set_last_error(0)
    try:
        ret = _ShellExecuteW(None, verb, target, params or None, cwd or None, SW_SHOWNORMAL)
    except OSError as exc:
        return False, f"调用系统接口失败：{exc}"
    code = int(ret or 0)
    if code > 32:
        return True, ""
    last = ctypes.get_last_error() or err
    if last == ERROR_CANCELLED:
        return False, "已取消管理员授权（UAC 弹窗被拒绝）"
    reasons = {
        0: "系统内存不足",
        2: "找不到指定的文件",
        3: "找不到指定的路径",
        5: "拒绝访问",
        31: "无法找到关联的应用程序（可能该文件类型没有默认打开方式）",
    }
    return False, reasons.get(code, f"启动失败（ShellExecute 返回 {code}，错误码 {last}）")


def terminate_pid(pid: int) -> tuple[bool, str]:
    """结束指定进程，先尝试原生 API，失败再用 taskkill 兜底。"""
    if not pid or pid <= 0:
        return False, "无效的进程号"
    handle = _OpenProcess(PROCESS_TERMINATE, False, int(pid))
    if handle:
        try:
            if _TerminateProcess(handle, 1):
                return True, ""
        finally:
            _CloseHandle(handle)
    # 原生失败（常见原因：目标进程权限更高），用 taskkill 再试一次
    try:
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
        proc = subprocess.run(
            ["taskkill", "/F", "/T", "/PID", str(int(pid))],
            capture_output=True,
            creationflags=flags,
            timeout=10,
        )
        # taskkill 的中文输出是系统 ANSI 编码（GBK），必须按 mbcs 解码；
        # 用 text=True 会让 Python 按 UTF-8 解码而抛 UnicodeDecodeError。
        raw = (proc.stdout or b"") + (proc.stderr or b"")
        msg = raw.decode("mbcs", errors="replace").strip()
        if proc.returncode == 0:
            return True, ""
        if proc.returncode == 128:
            # 128 = 找不到该进程，说明它已经自己退出了，对用户而言就是"已关闭"
            return True, ""
        if "拒绝访问" in msg or "Access is denied" in msg:
            return False, "权限不足（该程序以管理员身份运行，需以管理员身份关闭）"
        return False, msg or f"taskkill 返回 {proc.returncode}"
    except (OSError, subprocess.SubprocessError) as exc:
        return False, f"结束进程失败：{exc}"


# ---------------------------------------------------------------- 开机自启


RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
RUN_VALUE = "Loadout"
# 改名前的注册表值名，启用自启时要一并清掉，否则会开机启动两份
LEGACY_RUN_VALUES = ("StreamLauncher",)


def app_command() -> tuple[str, str]:
    """返回 (可执行文件, 参数前缀)，兼容源码运行与打包后运行两种情况。"""
    if getattr(sys, "frozen", False):
        return sys.executable, ""
    exe_dir = os.path.dirname(sys.executable)
    pyw = os.path.join(exe_dir, "pythonw.exe")
    py = pyw if os.path.exists(pyw) else sys.executable
    script = os.path.abspath(sys.argv[0])
    return py, f'"{script}"'


def is_autostart() -> bool:
    try:
        key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_READ)
    except OSError:
        return False
    try:
        # 旧版本留下的自启项也算「已开启」，用户取消勾选时才会被一起清掉
        for value_name in (RUN_VALUE, *LEGACY_RUN_VALUES):
            try:
                winreg.QueryValueEx(key, value_name)
                return True
            except OSError:
                continue
        return False
    finally:
        winreg.CloseKey(key)


def set_autostart(enable: bool) -> tuple[bool, str]:
    try:
        key = winreg.CreateKeyEx(
            winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE | winreg.KEY_QUERY_VALUE
        )
    except OSError as exc:
        return False, f"无法写入注册表：{exc}"
    try:
        if enable:
            exe, prefix = app_command()
            winreg.SetValueEx(key, RUN_VALUE, 0, winreg.REG_SZ, f'"{exe}" {prefix}'.strip())
            # 改名前的旧值必须清掉，否则开机时老版本也会被拉起来
            for legacy in LEGACY_RUN_VALUES:
                try:
                    winreg.DeleteValue(key, legacy)
                except FileNotFoundError:
                    pass
        else:
            for value_name in (RUN_VALUE, *LEGACY_RUN_VALUES):
                try:
                    winreg.DeleteValue(key, value_name)
                except FileNotFoundError:
                    pass
        return True, ""
    except OSError as exc:
        return False, f"写入注册表失败：{exc}"
    finally:
        winreg.CloseKey(key)


def relaunch_elevated(extra_args: str = "") -> tuple[bool, str]:
    """以管理员身份重新拉起自身，用于关闭高权限进程等需要提权的动作。"""
    exe, prefix = app_command()
    params = f"{prefix} {extra_args}".strip()
    return shell_execute(exe, params, "", "runas")
