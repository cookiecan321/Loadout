"""更新模块测试：用本地 HTTP 服务模拟 GitHub，不联网也能跑。

运行：python test_update.py
覆盖：版本比较、Release 解析（挑对的安装包）、下载完整性校验、404 文案、取消下载。
"""

from __future__ import annotations

import http.server
import json
import os
import sys
import tempfile
import threading

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

import appmeta  # noqa: E402
import updater  # noqa: E402

RESULTS: list[tuple[str, bool, str]] = []

PE_BYTES = b"MZ" + b"\x00" * 32 + b"fake-installer-body" * 64
BROKEN_BYTES = b"<html>502 bad gateway</html>"

STATE = {"base": ""}


class Handler(http.server.BaseHTTPRequestHandler):
    def do_GET(self):  # noqa: N802
        if self.path == "/latest":
            body = json.dumps(
                {
                    "tag_name": "v1.2.0",
                    "html_url": "https://example.invalid/releases/tag/v1.2.0",
                    "published_at": "2026-12-01T10:00:00Z",
                    "body": "## 更新内容\n\n- 修了启动顺序\n- 新增浅色主题\n",
                    "assets": [
                        {
                            "name": "Loadout.zip",
                            "size": 123,
                            "browser_download_url": STATE["base"] + "/zip",
                        },
                        {
                            "name": "Loadout-Setup-1.2.0.exe",
                            "size": len(PE_BYTES),
                            "browser_download_url": STATE["base"] + "/good",
                        },
                        {
                            "name": "checksums.txt",
                            "size": 10,
                            "browser_download_url": STATE["base"] + "/sum",
                        },
                    ],
                }
            ).encode("utf-8")
            self._send(body, "application/json")
        elif self.path == "/good":
            self._send(PE_BYTES, "application/octet-stream")
        elif self.path == "/broken":
            self._send(BROKEN_BYTES, "application/octet-stream")
        else:
            self.send_response(404)
            self.send_header("Content-Length", "0")
            self.end_headers()

    def _send(self, body: bytes, ctype: str):
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):  # 静音
        pass


def record(name: str, ok: bool, extra: str = ""):
    RESULTS.append((name, ok, extra))
    print(f"[{'OK ' if ok else 'FAIL'}] {name}" + (f" — {extra}" if extra and not ok else ""))


def main() -> int:
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    port = server.server_address[1]
    STATE["base"] = f"http://127.0.0.1:{port}"
    threading.Thread(target=server.serve_forever, daemon=True).start()

    # 把模块指向本地假 GitHub
    appmeta.LATEST_API = STATE["base"] + "/latest"
    appmeta.REPO_CONFIGURED = True
    def _tmp():
        path = os.path.join(tempfile.gettempdir(), f"loadout-upd-{port}")
        os.makedirs(path, exist_ok=True)
        return path

    updater.download_dir = _tmp

    try:
        # ---- 版本比较
        record("v 前缀能被剥离", updater.version_tuple("v1.2.3") == (1, 2, 3))
        record("两段版本补零", updater.version_tuple("1.2") == (1, 2, 0))
        record("beta 后缀不干扰", updater.version_tuple("1.2.3-beta.1") == (1, 2, 3))
        record("1.1.0 比 1.0.0 新", updater.is_newer("1.1.0", "1.0.0"))
        record("1.0.0 不比 1.0.0 新", not updater.is_newer("1.0.0", "1.0.0"))
        record("1.0.0 不比 1.0.1 新", not updater.is_newer("1.0.0", "1.0.1"))
        record("1.0.10 比 1.0.9 新", updater.is_newer("1.0.10", "1.0.9"))

        # ---- 解析 Release
        release = updater.check_latest()
        record("拿到版本号", release.version == "1.2.0", release.version)
        record("优先挑 Setup 安装包", release.asset_name == "Loadout-Setup-1.2.0.exe", release.asset_name)
        record("体积解析正确", release.asset_size == len(PE_BYTES), str(release.asset_size))
        record("更新说明非空", "启动顺序" in release.notes)
        record("判定为新版本", updater.is_newer(release.version))

        # ---- 下载
        seen: list[tuple[int, int]] = []
        path = updater.download(release, progress=lambda d, t: seen.append((d, t)))
        record("文件已落盘", os.path.isfile(path), path)
        with open(path, "rb") as fh:
            record("内容与源一致", fh.read() == PE_BYTES)
        record("进度条走到 100%", seen and seen[-1][0] == len(PE_BYTES))

        # ---- 下载到垃圾数据要拒绝
        bad = updater.ReleaseInfo(
            tag="v9.9.9",
            version="9.9.9",
            asset_url=STATE["base"] + "/broken",
            asset_name="Loadout-Setup-9.9.9.exe",
            asset_size=len(BROKEN_BYTES),
        )
        try:
            updater.download(bad)
            record("非 PE 文件被拒绝", False, "居然通过了")
        except updater.UpdateError as exc:
            record("非 PE 文件被拒绝", True, str(exc))
            leftovers = [
                n
                for n in os.listdir(updater.download_dir())
                if n.startswith(bad.asset_name)
            ]
            record("垃圾文件与 .part 都已清理", not leftovers, "、".join(leftovers))

        # ---- 取消下载
        cancelled = {"v": False}
        try:
            updater.download(
                release,
                should_cancel=lambda: True,
            )
            record("可中途取消", False, "没有抛错")
        except updater.UpdateError as exc:
            record("可中途取消", "取消" in str(exc), str(exc))

        # ---- 404 / 无版本
        appmeta.LATEST_API = STATE["base"] + "/nope"
        try:
            updater.check_latest()
            record("404 给出人话提示", False, "没有抛错")
        except updater.UpdateError as exc:
            record("404 给出人话提示", "还没发布" in str(exc), str(exc))

        # ---- 仓库地址没配时不要瞎请求
        appmeta.REPO_CONFIGURED = False
        try:
            updater.check_latest()
            record("未配置仓库时提前拦截", False, "没有抛错")
        except updater.UpdateError as exc:
            record("未配置仓库时提前拦截", "还没有配置" in str(exc), str(exc))
    finally:
        server.shutdown()
        server.server_close()

    failed = [name for name, ok, _ in RESULTS if not ok]
    print(f"\n共 {len(RESULTS)} 项，通过 {len(RESULTS) - len(failed)} 项，失败 {len(failed)} 项。")
    if failed:
        print("失败项：" + "、".join(failed))
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
