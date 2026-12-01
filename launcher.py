"""启动 / 关闭逻辑：把一条配置项变成真正的进程。

设计要点：
1. 普通启动走 subprocess.Popen，能拿到 PID，便于「一键关闭」精确结束进程；
2. 管理员启动只能走 ShellExecuteW("runas")，由系统弹出一次 UAC，拿不到 PID；
3. 绝不让启动器整体以管理员运行，否则每次开软件都要点 UAC，体验更差。
"""

from __future__ import annotations

import os
import subprocess

import winutil

CREATE_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)


def clean_target(target: str) -> str:
    return (target or "").strip().strip('"').strip()


def target_exists(target: str) -> bool:
    t = clean_target(target)
    if not t:
        return False
    if winutil.is_url(t):
        return True
    return os.path.exists(t)


def _work_dir(item: dict, target: str) -> str | None:
    cwd = (item.get("cwd") or "").strip()
    if cwd and os.path.isdir(cwd):
        return cwd
    if not winutil.is_url(target) and os.path.isfile(target):
        parent = os.path.dirname(target)
        if os.path.isdir(parent):
            return parent
    return None


def start_item(item: dict) -> tuple[bool, str, int | None]:
    """启动一个条目，返回 (是否成功, 失败原因, 进程号)。"""
    target = clean_target(item.get("target"))
    admin = item.get("mode") == "admin"

    if not target:
        return False, "没有设置目标路径", None
    if not target_exists(target):
        return False, f"路径不存在：{target}", None

    args_raw = (item.get("args") or "").strip()
    cwd = _work_dir(item, target)

    # ---- URL 协议（steam://、obs64:// 等）：只能普通启动
    if winutil.is_url(target):
        if admin:
            return False, "URL 协议类目标不支持以管理员身份启动，请改为普通启动", None
        ok, msg = winutil.shell_execute(target)
        return ok, msg, None

    ext = os.path.splitext(target)[1].lower()

    # ---- 以管理员身份启动：统一走 runas
    if admin:
        if os.path.isdir(target):
            return False, "文件夹不支持以管理员身份启动", None
        if ext in (".bat", ".cmd"):
            ok, msg = winutil.shell_execute("cmd.exe", f'/c "{target}" {args_raw}'.strip(), cwd, "runas")
        else:
            # .exe / .lnk / 其他带关联的类型
            ok, msg = winutil.shell_execute(target, args_raw, cwd, "runas")
        return ok, msg, None

    # ---- 普通启动
    if os.path.isdir(target):
        try:
            os.startfile(target)  # type: ignore[attr-defined]
            return True, "", None
        except OSError as exc:
            return False, f"打开文件夹失败：{exc}", None

    if ext in (".bat", ".cmd"):
        try:
            argv = ["cmd.exe", "/c", target] + winutil.split_args(args_raw)
            proc = subprocess.Popen(argv, cwd=cwd, creationflags=CREATE_NO_WINDOW, close_fds=True)
            return True, "", proc.pid
        except OSError as exc:
            return False, f"启动批处理失败：{exc}", None

    if ext == ".exe":
        try:
            argv = [target] + winutil.split_args(args_raw)
            proc = subprocess.Popen(argv, cwd=cwd, close_fds=True)
            return True, "", proc.pid
        except OSError as exc:
            # 程序自身清单要求提权时，CreateProcess 会失败并返回 WinError 740，
            # 这里必须翻译成人话，否则用户只看到「请求的操作需要提升」会一头雾水。
            if getattr(exc, "winerror", None) == 740:
                return False, "该程序要求管理员权限，请把启动方式改为「管理员身份启动」", None
            if isinstance(exc, PermissionError) or getattr(exc, "winerror", None) == 5:
                return False, "拒绝访问，可能需要在启动方式里选择「管理员身份启动」", None
            return False, f"启动失败：{exc}", None

    # ---- .lnk 快捷方式及其他带默认关联的类型
    ok, msg = winutil.shell_execute(target, args_raw, cwd)
    return ok, msg, None


def close_pids(entries: list[dict]) -> tuple[int, list[str]]:
    """按记录结束进程，返回 (成功数, 失败描述列表)。"""
    ok_count = 0
    failures: list[str] = []
    for entry in entries:
        name = entry.get("name") or f"PID {entry.get('pid')}"
        pid = entry.get("pid")
        if not pid:
            failures.append(f"{name}：未记录进程号（管理员启动的程序无法跟踪，请手动关闭）")
            continue
        ok, msg = winutil.terminate_pid(int(pid))
        if ok:
            ok_count += 1
        else:
            failures.append(f"{name}：{msg}")
    return ok_count, failures
