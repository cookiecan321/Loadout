"""集成测试：真实拉起进程，验证场景隔离、串行启动、PID 记录与一键关闭。

运行：python test_flow.py
使用 offscreen 平台，不会弹窗打扰桌面（UAC 环节不在自动测试范围内）。
"""

from __future__ import annotations

import os
import sys
import tempfile
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

import config  # noqa: E402

# 把配置目录指到临时目录，测试不污染真实配置
config._cached_dir = tempfile.mkdtemp(prefix="sl_cfg_")

RESULTS: list[tuple[str, bool, str]] = []


def record(name: str, ok: bool, extra: str = ""):
    RESULTS.append((name, ok, extra))


def pid_alive(pid) -> bool:
    """只读查询：判断进程是否还活着。"""
    import ctypes
    from ctypes import wintypes

    if not pid:
        return False
    PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
    STILL_ACTIVE = 259
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    handle = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, int(pid))
    if not handle:
        return False
    try:
        code = wintypes.DWORD()
        if not kernel32.GetExitCodeProcess(handle, ctypes.byref(code)):
            return False
        return code.value == STILL_ACTIVE
    finally:
        kernel32.CloseHandle(handle)


def count_cards(win) -> int:
    from ui_main import ItemCard

    total = 0
    for i in range(win.card_layout.count()):
        if isinstance(win.card_layout.itemAt(i).widget(), ItemCard):
            total += 1
    return total


def main() -> int:
    # ---- 准备测试配置：两个场景、四个启动项
    tmpdir = tempfile.mkdtemp(prefix="sl_files_")
    marker = os.path.join(tmpdir, "bat_ran.txt")
    bat_path = os.path.join(tmpdir, "hello.bat")
    with open(bat_path, "w", encoding="utf-8") as fh:
        fh.write(f'@echo off\r\necho ran > "{marker}"\r\n')

    exe = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "notepad.exe")
    record("notepad.exe 存在", os.path.exists(exe), exe)

    scene_a = config.new_scene("开播", index=0)
    scene_b = config.new_scene("下播", index=1)

    def make_item(name, target, scene_id, delay=0.0, enabled=True):
        item = config.new_item(name, target, scene_id)
        item["delay"] = delay
        item["enabled"] = enabled
        return item

    data = config.default_config()
    data["settings"].update({"minimize_after_launch": False, "hotkey_enabled": False})
    data["scenes"] = [scene_a, scene_b]
    data["current_scene"] = scene_a["id"]
    data["items"] = [
        make_item("记事本", exe, scene_a["id"]),
        make_item("测试批处理", bat_path, scene_a["id"], delay=0.3),
        make_item("被停用的项", exe, scene_a["id"], enabled=False),
        make_item("下播专用", exe, scene_b["id"]),
    ]
    ok, msg = config.save_config(data)
    record("写入测试配置", ok, msg)

    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QApplication

    import ui_main

    app = QApplication(sys.argv)
    app.setStyleSheet(ui_main.DARK_QSS)
    win = ui_main.MainWindow(app)
    win.show()

    # ---- 场景隔离
    record("两个场景都加载了", len(win.scenes) == 2, str(len(win.scenes)))
    record("当前场景卡片数 = 3", count_cards(win) == 3, str(count_cards(win)))
    record("启动按钮带场景名", "开播" in win.btn_start.text(), win.btn_start.text())

    win.select_scene(scene_b["id"])
    record("切到「下播」后只剩 1 张卡", count_cards(win) == 1, str(count_cards(win)))
    record("visible_items 只返回本场景", len(win.visible_items()) == 1, str(len(win.visible_items())))

    win.select_scene(scene_a["id"])
    record("切回「开播」恢复 3 张卡", count_cards(win) == 3, str(count_cards(win)))

    # ---- 串行启动
    state = {"done": False, "t0": time.time()}

    def poll():
        if win._worker is None and win._running_items:
            state["done"] = True
            app.quit()
        elif time.time() - state["t0"] > 20:
            app.quit()

    win.on_start_clicked()
    record("启动中禁止重复触发", not win.btn_start.isEnabled())

    timer = QTimer()
    timer.timeout.connect(poll)
    timer.start(200)
    app.exec()

    record("启动流程在 20 秒内结束", state["done"])

    session = config.load_session().get("entries", [])
    record("只启动了当前场景的 2 个（停用项被跳过）", len(session) == 2, str(len(session)))
    record("另一个场景的程序没被启动", all(e.get("name") != "下播专用" for e in session))
    record("批处理确实执行了", os.path.exists(marker), marker)
    record("失败列表为空", not win._failures, str(win._failures))

    # ---- 一键关闭
    import launcher

    ok_count, failures = launcher.close_pids(session)
    record("一键关闭无失败项", not failures, str(failures))
    record("关闭数量正确", ok_count == len(session), f"{ok_count}/{len(session)}")
    time.sleep(0.5)
    still_alive = [e for e in session if pid_alive(e.get("pid"))]
    record("进程已真正结束", not still_alive, f"仍存活 {[e.get('name') for e in still_alive]}")

    config.save_session([])
    win.quit_app()

    print("\n===== 集成测试结果 =====")
    failed = 0
    for name, ok, extra in RESULTS:
        print(f"  [{'OK' if ok else 'FAIL'}]   {name}" + (f"  -> {extra}" if extra and not ok else ""))
        if not ok:
            failed += 1
    print(f"\n通过 {len(RESULTS) - failed} 项，失败 {failed} 项")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
