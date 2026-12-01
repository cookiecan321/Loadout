"""全局热键：RegisterHotKey + Qt 原生事件过滤器。

不依赖 keyboard / pynput 之类的第三方库，也不需要管理员权限。
注册失败（例如被其它软件占用）只返回 False，不影响主流程。
"""

from __future__ import annotations

import ctypes
from ctypes import wintypes

try:  # 允许在没有安装 Qt 的环境里单独测试热键字符串解析
    from PySide6.QtCore import QAbstractNativeEventFilter, QObject, Signal

    _HAS_QT = True
except ImportError:  # pragma: no cover
    _HAS_QT = False

    class QAbstractNativeEventFilter:  # type: ignore[no-redef]
        pass

    class QObject:  # type: ignore[no-redef]
        def __init__(self, *args, **kwargs):
            pass

    def Signal(*args, **kwargs):  # type: ignore[no-redef]
        return None

user32 = ctypes.WinDLL("user32", use_last_error=True)

WM_HOTKEY = 0x0312
MOD_ALT = 0x0001
MOD_CONTROL = 0x0002
MOD_SHIFT = 0x0004
MOD_WIN = 0x0008

_RegisterHotKey = user32.RegisterHotKey
_RegisterHotKey.restype = wintypes.BOOL
_RegisterHotKey.argtypes = [wintypes.HWND, ctypes.c_int, wintypes.UINT, wintypes.UINT]

_UnregisterHotKey = user32.UnregisterHotKey
_UnregisterHotKey.restype = wintypes.BOOL
_UnregisterHotKey.argtypes = [wintypes.HWND, ctypes.c_int]

HOTKEY_ID = 0xB001

_SPECIAL_KEYS = {
    "SPACE": 0x20,
    "ENTER": 0x0D,
    "RETURN": 0x0D,
    "ESC": 0x1B,
    "ESCAPE": 0x1B,
    "TAB": 0x09,
    "INSERT": 0x2D,
    "DELETE": 0x2E,
    "HOME": 0x24,
    "END": 0x23,
    "PAGEUP": 0x21,
    "PAGEDOWN": 0x22,
    "UP": 0x26,
    "DOWN": 0x28,
    "LEFT": 0x25,
    "RIGHT": 0x27,
}


def parse_hotkey(spec: str) -> tuple[int, int] | None:
    """把 'Ctrl+Alt+L' 解析成 (修饰键, 虚拟键码)；无法识别返回 None。"""
    if not spec or not spec.strip():
        return None
    parts = [p.strip() for p in spec.replace("＋", "+").split("+") if p.strip()]
    if not parts:
        return None
    mods = 0
    key_token = parts[-1]
    for token in parts[:-1]:
        low = token.lower()
        if low in ("ctrl", "control"):
            mods |= MOD_CONTROL
        elif low == "alt":
            mods |= MOD_ALT
        elif low == "shift":
            mods |= MOD_SHIFT
        elif low in ("win", "meta", "super"):
            mods |= MOD_WIN
        else:
            return None

    token = key_token.upper()
    if len(token) == 1 and (token.isascii() and token.isalnum()):
        return mods, ord(token)
    if token.startswith("F") and token[1:].isdigit():
        num = int(token[1:])
        if 1 <= num <= 24:
            return mods, 0x70 + num - 1
    if token in _SPECIAL_KEYS:
        return mods, _SPECIAL_KEYS[token]
    return None


class _HotkeyFilter(QAbstractNativeEventFilter):
    def __init__(self, callback):
        super().__init__()
        self._callback = callback

    def nativeEventFilter(self, eventType, message):  # noqa: N802
        try:
            et = eventType.decode() if isinstance(eventType, (bytes, bytearray)) else str(eventType)
            if "windows" in et:
                msg = ctypes.cast(int(message), ctypes.POINTER(wintypes.MSG)).contents
                if msg.message == WM_HOTKEY and int(msg.wParam) == HOTKEY_ID:
                    self._callback()
        except Exception:
            pass
        return False, 0


class HotkeyManager(QObject):
    """生命周期与主窗口一致，窗口关闭时记得调用 unregister()。"""

    activated = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._filter = _HotkeyFilter(self._on_hotkey)
        self._registered = False
        self._hwnd = 0
        self._app = None

    def _on_hotkey(self):
        self.activated.emit()

    def register(self, app, hwnd: int, spec: str) -> tuple[bool, str]:
        self.unregister()
        if self._app is None:
            self._app = app
            app.installNativeEventFilter(self._filter)
        parsed = parse_hotkey(spec)
        if not parsed:
            return False, f"无法识别的热键格式：{spec}（示例：Ctrl+Alt+L）"
        mods, vk = parsed
        self._hwnd = int(hwnd or 0)
        if not _RegisterHotKey(self._hwnd, HOTKEY_ID, mods, vk):
            err = ctypes.get_last_error()
            return False, f"热键 {spec} 注册失败（可能已被其它软件占用，错误码 {err}）"
        self._registered = True
        return True, ""

    def unregister(self) -> None:
        if self._registered:
            try:
                _UnregisterHotKey(self._hwnd, HOTKEY_ID)
            except OSError:
                pass
            self._registered = False

    def dispose(self) -> None:
        """窗口关闭时调用：注销热键并摘掉原生事件过滤器。

        过滤器是挂在 QApplication 上的。如果应用比这个对象活得久，
        Qt 退出时会去回调一个已经销毁的过滤器，造成退出瞬间的崩溃。
        注册热键时会重新挂上，所以摘掉是安全的。
        """
        self.unregister()
        if self._app is not None:
            try:
                self._app.removeNativeEventFilter(self._filter)
            except Exception:
                pass
            self._app = None
