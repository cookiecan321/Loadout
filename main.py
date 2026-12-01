"""Loadout —— 程序入口。

用法：
    python main.py                       正常启动界面
    python main.py --kill-all            以管理员身份运行，静默关闭上次启动的进程
    python main.py --apply-update <exe>  更新用副进程：等主程序退出后拉起安装包
"""

from __future__ import annotations

import os
import sys

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)


def kill_all_silent() -> int:
    """供提权后的实例调用：把 session.json 里记录的进程全部结束。"""
    import config
    import launcher

    entries = config.load_session().get("entries", [])
    if entries:
        launcher.close_pids(entries)
        config.save_session([])
    return 0


# 窗口和 QApplication 必须活得比 main() 更久。
# 如果它们是 main() 的局部变量，函数返回时两者会被同时销毁，
# 而「QApplication 先于窗口被销毁」在 Qt 里是未定义行为，
# 表现为退出时随机 access violation（约 40% 概率，且没有任何 Python 栈）。
# 放到模块级，由解释器退出时按 PySide6 的顺序统一回收，就不会崩。
_APP = None
_WINDOW = None


def main() -> int:
    global _APP, _WINDOW

    argv = sys.argv[1:]

    if "--kill-all" in argv:
        return kill_all_silent()

    # 更新副进程：主程序已经准备退出，这里只负责等一下再拉起安装包
    if "--apply-update" in argv:
        import updater

        index = argv.index("--apply-update")
        installer = argv[index + 1] if len(argv) > index + 1 else ""
        return updater.apply_update(installer)

    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QApplication

    from ui_main import DARK_QSS, MainWindow, make_app_icon

    _APP = QApplication(sys.argv)
    _APP.setApplicationName("Loadout")
    _APP.setApplicationDisplayName("Loadout")
    _APP.setWindowIcon(make_app_icon())
    _APP.setStyleSheet(DARK_QSS)

    _WINDOW = MainWindow(_APP)
    _WINDOW.show()

    if "--smoke" in argv:  # 自检用：启动后自动退出，不打扰使用
        QTimer.singleShot(1500, _WINDOW.quit_app)

    return _APP.exec()


if __name__ == "__main__":
    raise SystemExit(main())
