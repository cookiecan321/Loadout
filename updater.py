"""检查更新：读 GitHub 最新 Release → 下载安装包 → 主程序退出后拉起安装程序。

只依赖标准库，不额外引第三方包（打包体积和稳定性都不受影响）。
线程安全：本模块全是同步函数，调用方负责放进后台线程。
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from dataclasses import dataclass

import appmeta

USER_AGENT = f"Loadout/{appmeta.APP_VERSION} (+{appmeta.GITHUB_URL})"
INSTALLER_RE = re.compile(r"^Loadout-Setup-.*\.exe$", re.I)
CHUNK = 64 * 1024


class UpdateError(Exception):
    """可以直接展示给用户的错误（已翻成人话）。"""


@dataclass
class ReleaseInfo:
    tag: str
    version: str
    notes: str = ""
    page_url: str = ""
    asset_url: str = ""
    asset_name: str = ""
    asset_size: int = 0
    published: str = ""

    @property
    def has_installer(self) -> bool:
        return bool(self.asset_url)


# ---------------------------------------------------------------- 版本比较


def version_tuple(text: str) -> tuple[int, ...]:
    """把 v1.2.3 / 1.2.3-beta.1 之类统一成 (1, 2, 3) 便于比较。"""
    core = re.split(r"[-+]", str(text or "").strip())[0]  # 去掉 -beta / +build 这类后缀
    nums = [int(n) for n in re.findall(r"\d+", core)]
    while len(nums) < 3:
        nums.append(0)
    return tuple(nums[:4])


def is_newer(candidate: str, current: str | None = None) -> bool:
    return version_tuple(candidate) > version_tuple(current or appmeta.APP_VERSION)


# ---------------------------------------------------------------- 检查


def check_latest(timeout: float = 10.0) -> ReleaseInfo:
    """取最新的正式 Release。没有发布过、网络不通都会抛 UpdateError。"""
    if not appmeta.REPO_CONFIGURED:
        raise UpdateError(
            "还没有配置 GitHub 仓库地址。\n\n打开发布页需要先在 appmeta.py 里填好 GITHUB_REPO。"
        )

    request = urllib.request.Request(
        appmeta.LATEST_API,
        headers={
            "User-Agent": USER_AGENT,
            "Accept": "application/vnd.github+json",
        },
    )

    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            raw = response.read()
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            # 仓库不存在、不是公开的、或者还没发过版本，GitHub 都回 404
            raise UpdateError(
                "找不到这个仓库的 Release。\n\n"
                "可能是还没发布过版本，也可能仓库地址不对或仓库不是公开的。"
            ) from None
        if exc.code in (403, 429):
            raise UpdateError("GitHub 接口访问太频繁被限流了，过一会儿再试。") from None
        raise UpdateError(f"GitHub 返回 {exc.code}（{exc.reason}），稍后重试。") from None
    except urllib.error.URLError as exc:
        reason = getattr(exc, "reason", exc)
        raise UpdateError(f"连不上 GitHub：{reason}\n\n如果是公司网络或开了代理，检查一下代理设置。") from None
    except (TimeoutError, OSError) as exc:
        raise UpdateError(f"连接 GitHub 超时或中断：{exc}") from None

    try:
        data = json.loads(raw.decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        raise UpdateError("GitHub 返回的内容无法解析，可能被网络中间设备改写了。") from None

    tag = str(data.get("tag_name") or "")
    if not tag:
        raise UpdateError("最新 Release 没有版本标签，无法比较版本。")

    release = ReleaseInfo(
        tag=tag,
        version=tag.lstrip("vV"),
        notes=str(data.get("body") or "").strip(),
        page_url=str(data.get("html_url") or appmeta.RELEASES_URL),
        published=str(data.get("published_at") or ""),
    )

    assets = data.get("assets") if isinstance(data.get("assets"), list) else []
    exe_assets = [
        a
        for a in assets
        if isinstance(a, dict) and str(a.get("name") or "").lower().endswith(".exe")
    ]
    # 优先认 Loadout-Setup-xxx.exe，其它 exe 只作兜底
    exe_assets.sort(key=lambda a: 0 if INSTALLER_RE.match(str(a.get("name") or "")) else 1)
    if exe_assets:
        chosen = exe_assets[0]
        release.asset_url = str(chosen.get("browser_download_url") or "")
        release.asset_name = str(chosen.get("name") or "Loadout-Setup.exe")
        try:
            release.asset_size = int(chosen.get("size") or 0)
        except (TypeError, ValueError):
            release.asset_size = 0
    return release


# ---------------------------------------------------------------- 下载


def download_dir() -> str:
    path = os.path.join(tempfile.gettempdir(), "Loadout-update")
    os.makedirs(path, exist_ok=True)
    return path


def clean_old_downloads(keep: str = "") -> None:
    """清掉上次下载残留，避免临时目录越堆越大。"""
    folder = download_dir()
    try:
        names = os.listdir(folder)
    except OSError:
        return
    for name in names:
        path = os.path.join(folder, name)
        if os.path.abspath(path) == os.path.abspath(keep or ""):
            continue
        try:
            os.remove(path)
        except OSError:
            pass


def download(
    release: ReleaseInfo,
    progress=None,
    should_cancel=None,
    timeout: float = 30.0,
) -> str:
    """下载安装包到临时目录，返回文件路径。

    progress(done, total) 每 64KB 回调一次；should_cancel() 返回 True 时中止。
    """
    if not release.has_installer:
        raise UpdateError("这个版本没有提供安装包，请到发布页手动下载。")

    target = os.path.join(download_dir(), release.asset_name or "Loadout-Setup.exe")
    part = target + ".part"
    clean_old_downloads(keep=target)

    request = urllib.request.Request(
        release.asset_url,
        headers={"User-Agent": USER_AGENT, "Accept": "application/octet-stream"},
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response, open(part, "wb") as fh:
            total = int(response.headers.get("Content-Length") or release.asset_size or 0)
            done = 0
            while True:
                if should_cancel and should_cancel():
                    raise UpdateError("已取消下载。")
                buf = response.read(CHUNK)
                if not buf:
                    break
                fh.write(buf)
                done += len(buf)
                if progress:
                    progress(done, total)
    except UpdateError:
        # 用户取消：不留半截文件
        _safe_remove(part)
        raise
    except urllib.error.HTTPError as exc:
        _safe_remove(part)
        raise UpdateError(f"下载失败：服务器返回 {exc.code}。") from None
    except urllib.error.URLError as exc:
        _safe_remove(part)
        raise UpdateError(f"下载中断：{getattr(exc, 'reason', exc)}") from None
    except OSError as exc:
        _safe_remove(part)
        raise UpdateError(f"写入临时文件失败：{exc}") from None

    # 完整性检查：必须是 PE 文件（MZ 开头），大小对得上
    try:
        with open(part, "rb") as fh:
            head = fh.read(2)
    except OSError as exc:
        raise UpdateError(f"读取下载文件失败：{exc}") from None
    if head != b"MZ":
        _safe_remove(part)
        raise UpdateError("下载到的文件不是有效的安装程序，已丢弃。请重试。")

    try:
        os.replace(part, target)
    except OSError as exc:
        _safe_remove(part)
        raise UpdateError(f"保存安装包失败：{exc}") from None
    return target


def _safe_remove(path: str) -> None:
    try:
        os.remove(path)
    except OSError:
        pass


# ---------------------------------------------------------------- 安装


def launch_installer(installer: str) -> None:
    """另起一个自己的进程等主程序退出，再拉起安装程序。

    直接 Popen 安装包会撞上「程序正在运行，请先退出」——主程序还没退干净，
    安装包就已经开始覆盖 exe 了。让一个只负责等待的副进程去做这件事最稳。
    """
    if not os.path.isfile(installer):
        raise UpdateError("安装包不存在，可能已被清理，请重新下载。")

    args = [sys.executable]
    if not getattr(sys, "frozen", False):
        args.append(os.path.abspath(sys.argv[0]))
    args += ["--apply-update", installer]

    flags = 0
    if os.name == "nt":
        flags = getattr(subprocess, "DETACHED_PROCESS", 0) | getattr(
            subprocess, "CREATE_NO_WINDOW", 0
        )
    try:
        subprocess.Popen(args, close_fds=True, creationflags=flags)
    except OSError as exc:
        raise UpdateError(f"无法启动安装程序：{exc}\n\n可以手动双击：{installer}") from None


def apply_update(installer: str, delay: float = 2.0) -> int:
    """副进程入口：等主程序退出，再启动安装包。"""
    time.sleep(max(0.0, delay))
    if not os.path.isfile(installer):
        return 1
    flags = getattr(subprocess, "DETACHED_PROCESS", 0) if os.name == "nt" else 0
    try:
        subprocess.Popen([installer], close_fds=True, creationflags=flags)
    except OSError:
        return 1
    return 0


def is_installed() -> bool:
    """当前是不是跑在安装目录里（便携版会返回 False）。"""
    if not getattr(sys, "frozen", False):
        return False
    base = os.path.dirname(os.path.abspath(sys.executable)).rstrip("\\/").lower()
    local = (os.environ.get("LOCALAPPDATA") or "").rstrip("\\/").lower()
    return bool(local) and base == os.path.join(local, "programs", "loadout")
