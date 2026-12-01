"""界面层：场景标签栏 + 卡片式启动项列表 + 编辑/设置对话框 + 串行启动线程。

视觉基调：深底 + 紫青渐变强调色，圆角卡片、自绘开关、自定义场景标签。
"""

from __future__ import annotations

import os
import re
import sys

from PySide6.QtCore import (
    QEasingCurve,
    QFileInfo,
    QPoint,
    QPointF,
    QPropertyAnimation,
    QRectF,
    QSize,
    Qt,
    QThread,
    QTimer,
    QUrl,
    Property,
    Signal,
)
from PySide6.QtGui import (
    QBrush,
    QColor,
    QDesktopServices,
    QIcon,
    QKeySequence,
    QLinearGradient,
    QPainter,
    QPixmap,
    QPolygonF,
)
from PySide6.QtWidgets import (
    QAbstractButton,
    QApplication,
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFileDialog,
    QFileIconProvider,
    QFormLayout,
    QFrame,
    QGraphicsDropShadowEffect,
    QHBoxLayout,
    QInputDialog,
    QKeySequenceEdit,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMenu,
    QMessageBox,
    QProgressDialog,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QStyle,
    QSystemTrayIcon,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

import appmeta
import config
import launcher
import updater
import winutil
from hotkey import HotkeyManager

APP_TITLE = appmeta.APP_NAME
ACCENT_A = "#7C5CFF"
ACCENT_B = "#22D3EE"

DARK_QSS = """
* { font-family: "Microsoft YaHei UI", "Microsoft YaHei", "Segoe UI"; }
QWidget { color: #E8EDF8; font-size: 13px; }
QMainWindow, QDialog, QMessageBox { background: #0F1117; }
QWidget#root { background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
        stop:0 #141726, stop:0.45 #0F1117, stop:1 #101A22); }

QLabel#appTitle { font-size: 20px; font-weight: 800; color: #FFFFFF; letter-spacing: 0.6px; }
QLabel#appSub { font-size: 12px; color: #7F8AA3; }
QLabel#sectionHint { font-size: 12px; color: #6E7A93; }
QLabel#status { font-size: 12px; color: #8B96AE; }

QPushButton#ghost {
    background: #161B28; border: 1px solid #232B3D; border-radius: 9px;
    padding: 7px 14px; color: #AEB9CE; font-size: 12px;
}
QPushButton#ghost:hover { background: #1E2536; border-color: #35415C; color: #EAF0FB; }
QPushButton#ghost:pressed { background: #141926; }

QPushButton#soft {
    background: #171C2A; border: 1px solid #262E42; border-radius: 12px;
    padding: 12px 20px; color: #C2CBDE; font-size: 13px; font-weight: 600;
}
QPushButton#soft:hover { background: #1F2739; border-color: #35415C; color: #EDF2FB; }
QPushButton#soft:disabled { color: #5A6478; border-color: #1C2231; background: #141824; }

QPushButton#primary {
    border: none; border-radius: 14px; padding: 13px 32px;
    color: #0A0C12; font-size: 15px; font-weight: 800;
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
        stop:0 #7C5CFF, stop:0.55 #5B8CFF, stop:1 #22D3EE);
}
QPushButton#primary:hover {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
        stop:0 #8E72FF, stop:0.55 #6D9AFF, stop:1 #3CDCF2);
}
QPushButton#primary:pressed {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
        stop:0 #6B4DE8, stop:0.55 #4C7BEE, stop:1 #16BBD6);
}
QPushButton#primary:disabled {
    background: #171C29; color: #57617A; border: 1px solid #212838;
}

QPushButton#primarySmall {
    border: none; border-radius: 11px; padding: 9px 22px;
    color: #0A0C12; font-size: 13px; font-weight: 800;
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
        stop:0 #7C5CFF, stop:1 #22D3EE);
}
QPushButton#primarySmall:hover {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
        stop:0 #8E72FF, stop:1 #3CDCF2);
}

QPushButton#addScene {
    background: #161B28; border: 1px dashed #2C3549; border-radius: 17px;
    color: #8B96AE; font-size: 16px; font-weight: 700; padding: 4px 14px;
}
QPushButton#addScene:hover { border-color: #7C5CFF; color: #CBBFFF; background: #1A2032; }

QPushButton#cardMenu {
    background: transparent; border: none; color: #7A85A0;
    font-size: 19px; font-weight: 700; border-radius: 9px;
}
QPushButton#cardMenu:hover { background: #232B3D; color: #EDF2FB; }

QFrame#card { background: #161B27; border: 1px solid #212839; border-radius: 14px; }
QFrame#card:hover { background: #1B2132; border-color: #37425D; }
QFrame#card[off="1"] { background: #131722; border-color: #1B2130; }

QLabel#iconTile { background: #1E2537; border-radius: 11px; }
QLabel#itemName { font-size: 14px; font-weight: 700; color: #EDF2FB; }
QLabel#itemPath { font-size: 11px; color: #6E7A93; }

QLabel#badgeAdmin {
    background: rgba(251, 191, 36, 16%); color: #FBBF24;
    border-radius: 7px; padding: 2px 7px; font-size: 11px; font-weight: 600;
}
QLabel#badgeDelay {
    background: rgba(34, 211, 238, 14%); color: #5EE7F5;
    border-radius: 7px; padding: 2px 7px; font-size: 11px; font-weight: 600;
}
QLabel#badgeOff {
    background: rgba(148, 163, 184, 14%); color: #93A0B8;
    border-radius: 7px; padding: 2px 7px; font-size: 11px; font-weight: 600;
}
QLabel#badgeWarn {
    background: rgba(251, 113, 133, 16%); color: #FB7185;
    border-radius: 7px; padding: 2px 7px; font-size: 11px; font-weight: 600;
}

QFrame#emptyPanel { background: transparent; }
QLabel#emptyTitle { font-size: 15px; font-weight: 700; color: #C6D0E4; }
QLabel#emptyHint { font-size: 12px; color: #6E7A93; }

QScrollArea { border: none; background: transparent; }
QScrollArea > QWidget > QWidget { background: transparent; }
QScrollBar:vertical { background: transparent; width: 8px; margin: 2px 0; }
QScrollBar::handle:vertical { background: #2A3348; border-radius: 4px; min-height: 30px; }
QScrollBar::handle:vertical:hover { background: #3B4763; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical { background: transparent; }
QScrollBar:horizontal { background: transparent; height: 8px; }
QScrollBar::handle:horizontal { background: #2A3348; border-radius: 4px; min-width: 30px; }
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal { width: 0; }

QLineEdit, QComboBox, QDoubleSpinBox, QKeySequenceEdit {
    background: #141927; border: 1px solid #252E42; border-radius: 9px;
    padding: 8px 10px; color: #E8EDF8; selection-background-color: #7C5CFF;
}
QLineEdit:focus, QComboBox:focus, QDoubleSpinBox:focus, QKeySequenceEdit:focus {
    border-color: #7C5CFF;
}
QComboBox::drop-down { border: none; width: 22px; }
QComboBox QAbstractItemView {
    background: #161B28; border: 1px solid #29324A; border-radius: 8px;
    selection-background-color: #7C5CFF; padding: 4px;
}
QCheckBox { color: #B7C1D6; spacing: 8px; }
QCheckBox::indicator {
    width: 16px; height: 16px; border-radius: 5px;
    border: 1px solid #2E3850; background: #141927;
}
QCheckBox::indicator:checked { background: #7C5CFF; border-color: #7C5CFF; }

QLabel#formLabel { color: #96A2BA; }
QLabel#hint { color: #6E7A93; font-size: 11px; }

QDialogButtonBox QPushButton {
    background: #1A2031; border: 1px solid #283146; border-radius: 9px;
    padding: 8px 20px; color: #C2CBDE; font-weight: 600;
}
QDialogButtonBox QPushButton:hover { background: #232C41; color: #EDF2FB; }
QDialogButtonBox QPushButton:default {
    border: none; color: #0A0C12;
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
        stop:0 #7C5CFF, stop:1 #22D3EE);
}

QMenu { background: #161B28; border: 1px solid #29324A; border-radius: 10px; padding: 6px; }
QMenu::item { padding: 7px 26px 7px 18px; border-radius: 7px; color: #C2CBDE; }
QMenu::item:selected { background: #232C41; color: #FFFFFF; }
QMenu::item:disabled { color: #5A6478; }
QMenu::separator { height: 1px; background: #242C3F; margin: 5px 10px; }

QToolTip {
    background: #161B28; color: #DCE4F2; border: 1px solid #2C3549;
    padding: 5px 8px; border-radius: 6px;
}

QTextBrowser {
    background: #121722; border: 1px solid #232B3D; border-radius: 10px;
    padding: 10px 12px; color: #C6D0E4; selection-background-color: #7C5CFF;
}

QProgressBar {
    background: #141927; border: 1px solid #252E42; border-radius: 7px;
    height: 14px; text-align: center; color: #C6D0E4; font-size: 11px;
}
QProgressBar::chunk {
    border-radius: 6px;
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #7C5CFF, stop:1 #22D3EE);
}
"""


# 图标几何统一放在 appicon 模块，界面层只做转发：
# 窗口/托盘用 make_app_icon()，exe 文件图标用同模块生成的 app.ico，两处不会走样。
from appicon import make_app_icon  # noqa: E402,F401  (放在 QSS 之后保持文件结构)


def make_play_icon(color: str = "#0A0C12", size: int = 16) -> QIcon:
    """自绘三角形播放图标，避免依赖字体里的 ▶ 字符。"""
    pm = QPixmap(size, size)
    pm.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pm)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor(color))
    painter.drawPolygon(
        QPolygonF(
            [
                QPointF(size * 0.24, size * 0.13),
                QPointF(size * 0.86, size * 0.5),
                QPointF(size * 0.24, size * 0.87),
            ]
        )
    )
    painter.end()
    return QIcon(pm)


def _elide(label: QLabel, text: str, width: int) -> str:
    metrics = label.fontMetrics()
    return metrics.elidedText(text, Qt.TextElideMode.ElideMiddle, max(40, width))


def repolish(widget: QWidget) -> None:
    """动态属性变更后让 QSS 重新生效。"""
    widget.style().unpolish(widget)
    widget.style().polish(widget)
    widget.update()


# ---------------------------------------------------------------- 自定义控件


class ElidedLabel(QLabel):
    """路径太长时中间省略，避免把卡片撑爆。"""

    def __init__(self, text: str = "", parent=None):
        super().__init__(parent)
        self._full = text or ""
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.setMinimumWidth(60)
        self.setToolTip(self._full)
        self._apply()

    def setFullText(self, text: str):
        self._full = text or ""
        self.setToolTip(self._full)
        self._apply()

    def resizeEvent(self, event):  # noqa: N802
        super().resizeEvent(event)
        self._apply()

    def _apply(self):
        super().setText(_elide(self, self._full, self.width() - 2))


class ToggleSwitch(QAbstractButton):
    """自绘的开关，带滑动动画。"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setCheckable(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedSize(46, 26)
        self._knob = 0.0
        self._anim = QPropertyAnimation(self, b"knob", self)
        self._anim.setDuration(150)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.clicked.connect(self._animate)

    def _get_knob(self) -> float:
        return self._knob

    def _set_knob(self, value: float):
        self._knob = float(value)
        self.update()

    knob = Property(float, _get_knob, _set_knob)

    def _animate(self):
        self._anim.stop()
        self._anim.setStartValue(self._knob)
        self._anim.setEndValue(1.0 if self.isChecked() else 0.0)
        self._anim.start()

    def setChecked(self, checked: bool):  # noqa: N802
        super().setChecked(checked)
        self._knob = 1.0 if checked else 0.0
        self.update()

    def paintEvent(self, event):  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)
        w, h = self.width(), self.height()
        radius = h / 2
        if self.isChecked():
            grad = QLinearGradient(0, 0, w, 0)
            grad.setColorAt(0.0, QColor(ACCENT_A))
            grad.setColorAt(1.0, QColor(ACCENT_B))
            painter.setBrush(QBrush(grad))
        else:
            painter.setBrush(QColor("#2B3348"))
        painter.drawRoundedRect(QRectF(0, 0, w, h), radius, radius)

        diameter = h - 8
        x = 4 + self._knob * (w - 8 - diameter)
        painter.setBrush(QColor("#FFFFFF") if self.isChecked() else QColor("#8B96AE"))
        painter.drawEllipse(QRectF(x, 4, diameter, diameter))


class SceneChip(QPushButton):
    """场景标签：单击切换，双击改名，右键菜单。"""

    doubleClicked = Signal(str)
    menuRequested = Signal(str, object)

    def __init__(self, scene: dict, count: int, active: bool, parent=None):
        text = f"{scene['name']}  {count}" if count else scene["name"]
        super().__init__(text, parent)
        self.scene_id = scene["id"]
        self.setCheckable(True)
        self.setAutoExclusive(True)
        self.setChecked(active)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setMinimumHeight(34)
        accent = scene.get("accent") or ACCENT_A
        self.setStyleSheet(
            f"""
            QPushButton {{
                background: #151A28; border: 1px solid #242C3F; border-radius: 17px;
                padding: 6px 18px; color: #9AA6BD; font-size: 13px; font-weight: 600;
            }}
            QPushButton:hover {{ border-color: {accent}; color: #E9EFFB; }}
            QPushButton:checked {{
                background: {accent}; border: 1px solid {accent};
                color: #0B0E16; font-weight: 800;
            }}
            """
        )

    def mouseDoubleClickEvent(self, event):  # noqa: N802
        self.doubleClicked.emit(self.scene_id)

    def contextMenuEvent(self, event):  # noqa: N802
        self.menuRequested.emit(self.scene_id, event.globalPos())


class ItemCard(QFrame):
    """一条启动项卡片。"""

    toggled = Signal(str, bool)
    editRequested = Signal(str)
    deleteRequested = Signal(str)
    moveRequested = Signal(str, int)
    sceneMoveRequested = Signal(str, str)

    def __init__(self, item: dict, icon: QIcon, scenes: list[dict], parent=None):
        super().__init__(parent)
        self.item = item
        self._scenes = scenes
        self.setObjectName("card")
        self.setProperty("off", "0" if item.get("enabled", True) else "1")
        self.setFixedHeight(78)
        self.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.customContextMenuRequested.connect(self._on_context_menu)

        row = QHBoxLayout(self)
        row.setContentsMargins(14, 12, 12, 12)
        row.setSpacing(13)

        tile = QLabel()
        tile.setObjectName("iconTile")
        tile.setFixedSize(42, 42)
        tile.setAlignment(Qt.AlignmentFlag.AlignCenter)
        tile.setPixmap(icon.pixmap(28, 28))
        tile.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)

        middle = QVBoxLayout()
        middle.setSpacing(5)
        middle.setContentsMargins(0, 0, 0, 0)

        name_row = QHBoxLayout()
        name_row.setSpacing(7)
        name_row.setContentsMargins(0, 0, 0, 0)
        name = QLabel(item.get("name") or "(未命名)")
        name.setObjectName("itemName")
        name.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        name_row.addWidget(name)

        def add_badge(text: str, style: str) -> QLabel:
            badge = QLabel(text)
            badge.setObjectName(style)
            badge.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
            name_row.addWidget(badge)
            return badge

        if item.get("mode") == "admin":
            add_badge("管理员", "badgeAdmin")
        delay = float(item.get("delay") or 0)
        if delay:
            add_badge(f"等待 {delay:g}s", "badgeDelay")
        self.off_badge = add_badge("已停用", "badgeOff")
        self.off_badge.setVisible(not item.get("enabled", True))

        target = launcher.clean_target(item.get("target"))
        if target and not launcher.target_exists(target):
            add_badge("路径失效", "badgeWarn")

        name_row.addStretch(1)
        middle.addLayout(name_row)

        path = ElidedLabel(target or "未设置路径")
        path.setObjectName("itemPath")
        path.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        middle.addWidget(path)

        self.switch = ToggleSwitch()
        self.switch.setChecked(bool(item.get("enabled", True)))
        self.switch.clicked.connect(
            lambda: self.toggled.emit(self.item["id"], self.switch.isChecked())
        )

        menu_btn = QPushButton("···")
        menu_btn.setObjectName("cardMenu")
        menu_btn.setFixedSize(30, 30)
        menu_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        menu_btn.setToolTip("更多操作")
        menu_btn.clicked.connect(
            lambda: self._popup_menu(menu_btn.mapToGlobal(QPoint(0, menu_btn.height())))
        )

        row.addWidget(tile)
        row.addLayout(middle, 1)
        row.addWidget(self.switch)
        row.addWidget(menu_btn)

    # ---- 状态刷新（不重建控件，保证开关动画连贯）
    def apply_enabled(self, enabled: bool):
        self.setProperty("off", "0" if enabled else "1")
        self.off_badge.setVisible(not enabled)
        repolish(self)

    # ---- 菜单
    def _on_context_menu(self, pos):
        self._popup_menu(self.mapToGlobal(pos))

    def _popup_menu(self, global_pos):
        menu = QMenu(self)
        act_edit = menu.addAction("编辑")
        act_up = menu.addAction("上移")
        act_down = menu.addAction("下移")
        menu.addSeparator()
        sub = menu.addMenu("移动到其它场景")
        targets = [s for s in self._scenes if s["id"] != self.item.get("scene")]
        scene_map = {}
        if targets:
            for scene in targets:
                scene_map[sub.addAction(scene["name"])] = scene["id"]
        else:
            sub.setEnabled(False)
        menu.addSeparator()
        act_del = menu.addAction("删除")

        chosen = menu.exec(global_pos)
        if chosen is None:
            return
        if chosen is act_edit:
            self.editRequested.emit(self.item["id"])
        elif chosen is act_up:
            self.moveRequested.emit(self.item["id"], -1)
        elif chosen is act_down:
            self.moveRequested.emit(self.item["id"], 1)
        elif chosen is act_del:
            self.deleteRequested.emit(self.item["id"])
        else:
            for action, scene_id in scene_map.items():
                if chosen is action:
                    self.sceneMoveRequested.emit(self.item["id"], scene_id)
                    break


# ---------------------------------------------------------------- 编辑对话框


class EditDialog(QDialog):
    def __init__(self, item: dict | None, scenes: list[dict], default_scene: str, parent=None):
        super().__init__(parent)
        self.setWindowTitle("编辑程序" if item else "添加程序")
        self.setMinimumWidth(580)
        self.setWindowIcon(make_app_icon())

        data = config.normalize_item(item, default_scene) if item else config.new_item(
            scene_id=default_scene
        )

        self.name_edit = QLineEdit(data["name"])
        self.name_edit.setPlaceholderText("例如：OBS Studio")

        self.target_edit = QLineEdit(data["target"])
        self.target_edit.setPlaceholderText(r"例如：D:\Software\OBS\obs64.exe")

        btn_file = QPushButton("选文件")
        btn_file.setObjectName("ghost")
        btn_file.clicked.connect(self._pick_file)
        btn_dir = QPushButton("选文件夹")
        btn_dir.setObjectName("ghost")
        btn_dir.clicked.connect(self._pick_dir)
        target_row = QHBoxLayout()
        target_row.setContentsMargins(0, 0, 0, 0)
        target_row.setSpacing(6)
        target_row.addWidget(self.target_edit, 1)
        target_row.addWidget(btn_file)
        target_row.addWidget(btn_dir)
        target_box = QWidget()
        target_box.setLayout(target_row)

        self.args_edit = QLineEdit(data["args"])
        self.args_edit.setPlaceholderText("选填，例如：--minimize-to-tray")

        self.cwd_edit = QLineEdit(data["cwd"])
        self.cwd_edit.setPlaceholderText("选填，留空则使用目标所在目录")
        btn_cwd = QPushButton("浏览")
        btn_cwd.setObjectName("ghost")
        btn_cwd.clicked.connect(self._pick_cwd)
        cwd_row = QHBoxLayout()
        cwd_row.setContentsMargins(0, 0, 0, 0)
        cwd_row.setSpacing(6)
        cwd_row.addWidget(self.cwd_edit, 1)
        cwd_row.addWidget(btn_cwd)
        cwd_box = QWidget()
        cwd_box.setLayout(cwd_row)

        self.scene_combo = QComboBox()
        for scene in scenes:
            self.scene_combo.addItem(scene["name"], scene["id"])
        index = self.scene_combo.findData(data["scene"])
        self.scene_combo.setCurrentIndex(max(0, index))

        self.mode_combo = QComboBox()
        self.mode_combo.addItem("普通启动", "normal")
        self.mode_combo.addItem("以管理员身份启动（会弹 UAC）", "admin")
        self.mode_combo.setCurrentIndex(1 if data["mode"] == "admin" else 0)

        self.delay_spin = QDoubleSpinBox()
        self.delay_spin.setRange(0.0, 120.0)
        self.delay_spin.setSingleStep(0.5)
        self.delay_spin.setDecimals(1)
        self.delay_spin.setSuffix(" 秒")
        self.delay_spin.setValue(float(data["delay"]))

        self.enabled_check = QCheckBox("启用（关掉则这个场景启动时跳过它）")
        self.enabled_check.setChecked(bool(data["enabled"]))

        form = QFormLayout()
        form.setLabelAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        form.setHorizontalSpacing(12)
        form.setVerticalSpacing(10)
        # 让下拉框、数字框也撑满整行，否则只有两个字符宽，很难看
        form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
        # 统一控件高度，避免输入框 34px、按钮 28px 造成的参差不齐
        for widget in (
            self.name_edit,
            self.target_edit,
            self.args_edit,
            self.cwd_edit,
            self.scene_combo,
            self.mode_combo,
            self.delay_spin,
            btn_file,
            btn_dir,
            btn_cwd,
        ):
            widget.setFixedHeight(34)
        # QComboBox / QDoubleSpinBox 默认不会横向拉伸，显式放开
        for widget in (self.scene_combo, self.mode_combo, self.delay_spin):
            widget.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        form.addRow(self._label("名称 *"), self.name_edit)
        form.addRow(self._label("目标 *"), target_box)
        form.addRow(self._label("启动参数"), self.args_edit)
        form.addRow(self._label("工作目录"), cwd_box)
        form.addRow(self._label("所属场景"), self.scene_combo)
        form.addRow(self._label("启动方式"), self.mode_combo)
        form.addRow(self._label("启动前等待"), self.delay_spin)

        tip = QLabel("支持 exe、快捷方式(.lnk)、批处理(.bat)、文件夹，以及 steam:// 这类协议链接。")
        tip.setObjectName("hint")
        tip.setWordWrap(True)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        ok_btn = buttons.button(QDialogButtonBox.StandardButton.Ok)
        cancel_btn = buttons.button(QDialogButtonBox.StandardButton.Cancel)
        ok_btn.setText("保存")
        cancel_btn.setText("取消")
        ok_btn.setDefault(True)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 18, 20, 16)
        layout.setSpacing(12)
        layout.addLayout(form)
        layout.addWidget(self.enabled_check)
        layout.addWidget(tip)
        layout.addWidget(buttons)

        self._id = data["id"]

    @staticmethod
    def _label(text: str) -> QLabel:
        label = QLabel(text)
        label.setObjectName("formLabel")
        return label

    def _pick_file(self):
        path, _ = QFileDialog.getOpenFileName(
            self,
            "选择要启动的程序",
            os.path.dirname(self.target_edit.text()) or "",
            "程序与快捷方式 (*.exe *.lnk *.bat *.cmd);;所有文件 (*.*)",
        )
        if path:
            self.target_edit.setText(os.path.normpath(path))
            if not self.name_edit.text().strip():
                self.name_edit.setText(os.path.splitext(os.path.basename(path))[0])

    def _pick_dir(self):
        path = QFileDialog.getExistingDirectory(self, "选择文件夹", self.target_edit.text() or "")
        if path:
            self.target_edit.setText(os.path.normpath(path))

    def _pick_cwd(self):
        path = QFileDialog.getExistingDirectory(self, "选择工作目录", self.cwd_edit.text() or "")
        if path:
            self.cwd_edit.setText(os.path.normpath(path))

    def accept(self):  # noqa: N802
        name = self.name_edit.text().strip()
        target = self.target_edit.text().strip().strip('"')
        if not name:
            QMessageBox.warning(self, "无法保存", "请填写名称。")
            self.name_edit.setFocus()
            return
        if not target:
            QMessageBox.warning(self, "无法保存", "请填写目标路径。")
            self.target_edit.setFocus()
            return
        self.name_edit.setText(name)
        self.target_edit.setText(target)
        super().accept()

    def result_item(self) -> dict:
        return {
            "id": self._id,
            "name": self.name_edit.text().strip(),
            "target": self.target_edit.text().strip().strip('"'),
            "args": self.args_edit.text().strip(),
            "cwd": self.cwd_edit.text().strip().strip('"'),
            "mode": self.mode_combo.currentData(),
            "delay": float(self.delay_spin.value()),
            "enabled": self.enabled_check.isChecked(),
            "scene": self.scene_combo.currentData(),
        }


# ---------------------------------------------------------------- 设置对话框


class SettingsDialog(QDialog):
    def __init__(self, settings: dict, parent=None, on_check_update=None):
        super().__init__(parent)
        self.setWindowTitle("设置")
        self.setMinimumWidth(480)
        self.setWindowIcon(make_app_icon())
        self._on_check_update = on_check_update

        self.hotkey_check = QCheckBox("启用全局热键（窗口在后台也能触发一键启动）")
        self.hotkey_check.setChecked(bool(settings.get("hotkey_enabled", True)))

        self.hotkey_edit = QKeySequenceEdit()
        self.hotkey_edit.setKeySequence(QKeySequence(settings.get("hotkey") or "Ctrl+Alt+L"))

        self.minimize_check = QCheckBox("启动完成后自动最小化到系统托盘")
        self.minimize_check.setChecked(bool(settings.get("minimize_after_launch", True)))

        self.close_tray_check = QCheckBox("点关闭按钮时最小化到托盘（不退出程序）")
        self.close_tray_check.setChecked(bool(settings.get("close_to_tray", False)))

        self.autostart_check = QCheckBox("开机自动启动本程序")
        self.autostart_check.setChecked(winutil.is_autostart())

        self.update_check = QCheckBox("启动时自动检查更新（有新版本会弹窗提示）")
        self.update_check.setChecked(bool(settings.get("check_update", True)))

        tip = QLabel("热键示例：Ctrl+Alt+L、Ctrl+Shift+F9。提示注册失败说明被其它软件占用，换一个即可。")
        tip.setObjectName("hint")
        tip.setWordWrap(True)

        # 版本行：当前版本 + 手动检查更新
        version_row = QHBoxLayout()
        version_row.setSpacing(10)
        version_label = QLabel(f"当前版本 v{appmeta.APP_VERSION}")
        version_label.setObjectName("hint")
        self.btn_check_update = QPushButton("检查更新")
        self.btn_check_update.setObjectName("ghost")
        self.btn_check_update.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_check_update.clicked.connect(self._request_check)
        version_row.addWidget(version_label)
        version_row.addStretch(1)
        version_row.addWidget(self.btn_check_update)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.button(QDialogButtonBox.StandardButton.Ok).setText("保存")
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText("取消")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 18, 20, 16)
        layout.setSpacing(10)
        layout.addWidget(self.hotkey_check)
        layout.addWidget(self.hotkey_edit)
        layout.addWidget(tip)
        layout.addSpacing(4)
        layout.addWidget(self.minimize_check)
        layout.addWidget(self.close_tray_check)
        layout.addWidget(self.autostart_check)
        layout.addWidget(self.update_check)
        layout.addSpacing(6)
        layout.addLayout(version_row)
        layout.addWidget(buttons)

    def _request_check(self):
        if self._on_check_update:
            self._on_check_update()

    def values(self) -> dict:
        return {
            "hotkey_enabled": self.hotkey_check.isChecked(),
            "hotkey": self.hotkey_edit.keySequence().toString() or "Ctrl+Alt+L",
            "minimize_after_launch": self.minimize_check.isChecked(),
            "close_to_tray": self.close_tray_check.isChecked(),
            "check_update": self.update_check.isChecked(),
            "autostart": self.autostart_check.isChecked(),
        }


# ---------------------------------------------------------------- 更新

def _plain_notes(text: str, limit: int = 3000) -> str:
    """把 Release 里的 Markdown 压成能直接读的纯文本。"""
    text = (text or "").strip()
    if len(text) > limit:
        text = text[:limit].rstrip() + "\n…"
    if not text:
        return "这个版本没有写更新说明。"

    lines = []
    for line in text.splitlines():
        line = re.sub(r"^#{1,6}\s*", "", line)
        line = re.sub(r"^\s*[-*]\s+", "·  ", line)
        line = re.sub(r"\*\*(.+?)\*\*", r"\1", line)
        line = re.sub(r"`([^`]*)`", r"\1", line)
        line = re.sub(r"!?\[(.+?)\]\((.+?)\)", r"\1（\2）", line)
        lines.append(line.rstrip())

    spaced = []
    blank = False
    for line in lines:
        if line:
            spaced.append(line)
            blank = False
        elif not blank:
            spaced.append("")
            blank = True
    return "\n".join(spaced).strip()


class UpdateDialog(QDialog):
    """发现新版本时的详情窗：版本、体积、更新内容、三个出口。"""

    UPDATE_NOW = 1
    OPEN_PAGE = 2

    def __init__(self, release: updater.ReleaseInfo, parent=None):
        super().__init__(parent)
        self.release = release
        self.setWindowTitle("发现新版本")
        self.setWindowIcon(make_app_icon())
        self.setMinimumWidth(580)
        self.setWindowModality(Qt.WindowModality.ApplicationModal)

        title = QLabel(f"发现新版本 v{release.version}")
        title.setObjectName("appTitle")

        meta = [f"当前 v{appmeta.APP_VERSION}"]
        if release.published:
            meta.append(release.published[:10])
        if release.asset_size:
            meta.append(f"安装包 {release.asset_size / 1048576:.1f} MB")
        sub = QLabel(" · ".join(meta))
        sub.setObjectName("appSub")

        caption = QLabel("更新内容")
        caption.setObjectName("sectionHint")

        notes = QTextBrowser()
        notes.setPlainText(_plain_notes(release.notes))
        notes.setMinimumHeight(200)

        btn_now = QPushButton("立即更新" if release.has_installer else "打开发布页")
        btn_now.setObjectName("primarySmall")
        btn_now.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_now.clicked.connect(
            lambda: self.done(self.UPDATE_NOW if release.has_installer else self.OPEN_PAGE)
        )

        btn_page = QPushButton("打开发布页")
        btn_page.setObjectName("ghost")
        btn_page.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_page.clicked.connect(lambda: self.done(self.OPEN_PAGE))
        btn_page.setVisible(release.has_installer)

        btn_later = QPushButton("以后再说")
        btn_later.setObjectName("ghost")
        btn_later.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_later.clicked.connect(self.reject)

        row = QHBoxLayout()
        row.setSpacing(10)
        row.addWidget(btn_now)
        row.addWidget(btn_page)
        row.addStretch(1)
        row.addWidget(btn_later)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 20, 22, 18)
        layout.setSpacing(8)
        layout.addWidget(title)
        layout.addWidget(sub)
        layout.addSpacing(6)
        layout.addWidget(caption)
        layout.addWidget(notes, 1)

        # 便携版/绿色版更新后会落到标准安装目录，提前说清楚，免得用户以为程序跑了
        if getattr(sys, "frozen", False) and not updater.is_installed():
            hint = QLabel("当前不在标准安装目录，更新会安装到 %LOCALAPPDATA%\\Programs\\Loadout。")
            hint.setObjectName("hint")
            hint.setWordWrap(True)
            layout.addWidget(hint)

        layout.addSpacing(4)
        layout.addLayout(row)


# ---------------------------------------------------------------- 启动线程


class LauncherWorker(QThread):
    """串行启动：按顺序逐项启动，每项之间等待用户设定的秒数。"""

    progress = Signal(int, int, str)
    item_result = Signal(int, bool, str, object)
    finished_all = Signal(int, int)

    def __init__(self, items: list[dict], parent=None):
        super().__init__(parent)
        self._items = [dict(it) for it in items]
        self._cancelled = False

    def cancel(self):
        self._cancelled = True

    def run(self):
        total = len(self._items)
        ok_count = 0
        fail_count = 0
        for idx, item in enumerate(self._items):
            if self._cancelled:
                break
            delay = max(0.0, float(item.get("delay") or 0))
            waited = 0.0
            while waited < delay and not self._cancelled:
                self.msleep(100)
                waited += 0.1
            if self._cancelled:
                break
            self.progress.emit(idx + 1, total, item.get("name") or item.get("target") or "")
            success, msg, pid = launcher.start_item(item)
            if success:
                ok_count += 1
            else:
                fail_count += 1
            self.item_result.emit(idx, success, msg, pid)
            self.msleep(120)  # 给界面一点时间刷新
        self.finished_all.emit(ok_count, fail_count)


# ---------------------------------------------------------------- 更新线程


class UpdateCheckWorker(QThread):
    """后台问 GitHub 要最新版本，别让界面卡在网络上。"""

    found = Signal(object)   # updater.ReleaseInfo
    failed = Signal(str)

    def run(self):
        try:
            release = updater.check_latest()
        except updater.UpdateError as exc:
            self.failed.emit(str(exc))
            return
        except Exception as exc:  # 兜底：线程里的异常不会冒到界面上
            self.failed.emit(f"检查更新失败：{exc}")
            return
        self.found.emit(release)


class UpdateDownloadWorker(QThread):
    progress = Signal(int, int)   # 已下载字节, 总字节（可能为 0）
    downloaded = Signal(str)      # 安装包路径
    failed = Signal(str)

    def __init__(self, release: updater.ReleaseInfo, parent=None):
        super().__init__(parent)
        self._release = release
        self._cancelled = False

    def cancel(self):
        self._cancelled = True

    def run(self):
        try:
            path = updater.download(
                self._release,
                progress=lambda done, total: self.progress.emit(done, total),
                should_cancel=lambda: self._cancelled,
            )
        except updater.UpdateError as exc:
            self.failed.emit(str(exc))
            return
        except Exception as exc:
            self.failed.emit(f"下载失败：{exc}")
            return
        self.downloaded.emit(path)


# ---------------------------------------------------------------- 主窗口


class MainWindow(QMainWindow):
    def __init__(self, app):
        super().__init__()
        self.app = app
        self.cfg = config.load_config()
        self.items: list[dict] = self.cfg["items"]
        self.scenes: list[dict] = self.cfg["scenes"]
        self.settings: dict = self.cfg["settings"]
        self.current_scene_id: str = self.cfg["current_scene"]
        self.load_warning = self.cfg.pop("_load_error", "")
        self.migrated_note = self.cfg.pop("_migrated", "")

        self._icon_provider = QFileIconProvider()
        self._icon_cache: dict[str, QIcon] = {}
        self._worker: LauncherWorker | None = None
        self._launching = False  # 显式标志：QThread 刚 start() 时 isRunning() 可能还是 False
        self._update_worker: UpdateCheckWorker | None = None
        self._download_worker: UpdateDownloadWorker | None = None
        self._running_items: list[dict] = []
        self._failures: list[tuple[str, str]] = []
        self._session: list[dict] = []
        self._tray_tip_shown = False

        self.setWindowTitle(APP_TITLE)
        self.setWindowIcon(make_app_icon())
        self.resize(980, 660)
        self.setMinimumSize(760, 540)
        self.setAcceptDrops(True)

        self._build_ui()
        self._build_tray()

        self.hotkey = HotkeyManager(self)
        self.hotkey.activated.connect(self.on_hotkey_triggered)

        geometry = self.settings.get("window_geometry")
        if geometry:
            try:
                from PySide6.QtCore import QByteArray

                self.restoreGeometry(QByteArray.fromBase64(geometry.encode("ascii")))
            except Exception:
                pass

        self.refresh_all()
        QTimer.singleShot(0, self._post_init)

    # ---------------------------------------------------- 界面搭建
    def _build_ui(self):
        central = QWidget()
        central.setObjectName("root")
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(22, 18, 22, 16)
        root.setSpacing(14)

        root.addLayout(self._build_header())
        root.addLayout(self._build_scene_bar())
        root.addWidget(self._build_card_area(), 1)
        root.addLayout(self._build_footer())

    def _build_header(self) -> QHBoxLayout:
        header = QHBoxLayout()
        header.setSpacing(12)

        logo = QLabel()
        logo.setPixmap(make_app_icon().pixmap(38, 38))
        logo.setFixedSize(38, 38)

        titles = QVBoxLayout()
        titles.setSpacing(2)
        title = QLabel(APP_TITLE)
        title.setObjectName("appTitle")
        self.sub_label = QLabel("")
        self.sub_label.setObjectName("appSub")
        titles.addWidget(title)
        titles.addWidget(self.sub_label)

        self.btn_import = QPushButton("导入")
        self.btn_import.setObjectName("ghost")
        self.btn_import.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_import.clicked.connect(self.import_config)
        self.btn_export = QPushButton("导出")
        self.btn_export.setObjectName("ghost")
        self.btn_export.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_export.clicked.connect(self.export_config)
        self.btn_settings = QPushButton("设置")
        self.btn_settings.setObjectName("ghost")
        self.btn_settings.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_settings.clicked.connect(self.open_settings)

        header.addWidget(logo)
        header.addLayout(titles)
        header.addStretch(1)
        header.addWidget(self.btn_import)
        header.addWidget(self.btn_export)
        header.addWidget(self.btn_settings)
        return header

    def _build_scene_bar(self) -> QHBoxLayout:
        row = QHBoxLayout()
        row.setSpacing(10)

        self.scene_scroll = QScrollArea()
        self.scene_scroll.setWidgetResizable(True)
        self.scene_scroll.setFixedHeight(46)
        self.scene_scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.scene_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.scene_scroll.setFrameShape(QFrame.Shape.NoFrame)

        self.scene_container = QWidget()
        self.scene_layout = QHBoxLayout(self.scene_container)
        self.scene_layout.setContentsMargins(0, 4, 0, 4)
        self.scene_layout.setSpacing(8)
        self.scene_scroll.setWidget(self.scene_container)

        self.btn_add_scene = QPushButton("+")
        self.btn_add_scene.setObjectName("addScene")
        self.btn_add_scene.setFixedSize(46, 34)
        self.btn_add_scene.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_add_scene.setToolTip("新建场景")
        self.btn_add_scene.clicked.connect(self.add_scene)

        row.addWidget(self.scene_scroll, 1)
        row.addWidget(self.btn_add_scene)
        return row

    def _build_card_area(self) -> QScrollArea:
        self.card_scroll = QScrollArea()
        self.card_scroll.setWidgetResizable(True)
        self.card_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.card_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

        self.card_host = QWidget()
        self.card_layout = QVBoxLayout(self.card_host)
        self.card_layout.setContentsMargins(0, 2, 6, 2)
        self.card_layout.setSpacing(10)
        self.card_scroll.setWidget(self.card_host)
        return self.card_scroll

    def _build_footer(self) -> QHBoxLayout:
        footer = QHBoxLayout()
        footer.setSpacing(10)

        self.btn_start = QPushButton("一键启动")
        self.btn_start.setObjectName("primary")
        self.btn_start.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_start.setMinimumHeight(50)
        self.btn_start.setIcon(make_play_icon())
        self.btn_start.setIconSize(QSize(14, 14))
        self.btn_start.clicked.connect(self.on_start_clicked)
        self._start_shadow = QGraphicsDropShadowEffect(self.btn_start)
        self._start_shadow.setBlurRadius(30)
        self._start_shadow.setColor(QColor(110, 90, 255, 130))
        self._start_shadow.setOffset(0, 6)
        self.btn_start.setGraphicsEffect(self._start_shadow)

        self.btn_cancel = QPushButton("取消")
        self.btn_cancel.setObjectName("soft")
        self.btn_cancel.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_cancel.clicked.connect(self.on_cancel_clicked)
        self.btn_cancel.hide()

        self.btn_close_all = QPushButton("全部关闭")
        self.btn_close_all.setObjectName("soft")
        self.btn_close_all.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_close_all.clicked.connect(self.on_close_all_clicked)

        self.btn_add = QPushButton("+  添加程序")
        self.btn_add.setObjectName("soft")
        self.btn_add.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_add.clicked.connect(self.add_item)

        self.status_label = QLabel("就绪")
        self.status_label.setObjectName("status")

        footer.addWidget(self.btn_start)
        footer.addWidget(self.btn_add)
        footer.addSpacing(6)
        footer.addWidget(self.btn_close_all)
        footer.addWidget(self.btn_cancel)
        footer.addStretch(1)
        footer.addWidget(self.status_label)
        return footer

    def _build_tray(self):
        self.tray = QSystemTrayIcon(make_app_icon(), self)
        self.tray.setToolTip(f"{APP_TITLE} v{appmeta.APP_VERSION}")
        menu = QMenu()
        act_show = menu.addAction("显示主窗口")
        act_show.triggered.connect(self.show_main)
        act_start = menu.addAction("启动当前场景")
        act_start.triggered.connect(self.on_start_clicked)
        act_close = menu.addAction("全部关闭")
        act_close.triggered.connect(self.on_close_all_clicked)
        menu.addSeparator()
        act_update = menu.addAction("检查更新…")
        act_update.triggered.connect(lambda: self.check_update(silent=False))
        menu.addSeparator()
        act_quit = menu.addAction("退出")
        act_quit.triggered.connect(self.quit_app)
        self.tray.setContextMenu(menu)
        self.tray.activated.connect(self._on_tray_activated)
        if QSystemTrayIcon.isSystemTrayAvailable():
            self.tray.show()

    def _post_init(self):
        if self.load_warning:
            QMessageBox.warning(self, "配置提示", self.load_warning)
        if self.migrated_note:
            self.set_status(self.migrated_note)
        self.register_hotkey()
        # 启动后等界面稳下来再去问 GitHub，失败也只是静默放过，不打扰使用
        if self.settings.get("check_update", True):
            QTimer.singleShot(6000, lambda: self.check_update(silent=True))

    # ---------------------------------------------------- 状态与刷新
    def current_scene(self) -> dict:
        scene = config.scene_by_id(self.scenes, self.current_scene_id)
        return scene or self.scenes[0]

    def visible_items(self) -> list[dict]:
        return [it for it in self.items if it.get("scene") == self.current_scene_id]

    def refresh_all(self):
        self.refresh_scene_bar()
        self.refresh_cards()
        self.update_footer()

    def refresh_scene_bar(self):
        while self.scene_layout.count():
            entry = self.scene_layout.takeAt(0)
            widget = entry.widget()
            if widget:
                widget.setParent(None)
                widget.deleteLater()

        for scene in self.scenes:
            count = sum(
                1
                for it in self.items
                if it.get("scene") == scene["id"] and it.get("enabled", True)
            )
            chip = SceneChip(scene, count, scene["id"] == self.current_scene_id, self.scene_container)
            chip.clicked.connect(lambda _=False, sid=scene["id"]: self.select_scene(sid))
            chip.doubleClicked.connect(self.rename_scene)
            chip.menuRequested.connect(self.scene_menu)
            self.scene_layout.addWidget(chip)
        self.scene_layout.addStretch(1)

    def refresh_cards(self):
        while self.card_layout.count():
            entry = self.card_layout.takeAt(0)
            widget = entry.widget()
            if widget:
                widget.setParent(None)
                widget.deleteLater()

        items = self.visible_items()
        if not items:
            self.card_layout.addStretch(1)
            self.card_layout.addWidget(
                self._build_empty_panel(), 0, Qt.AlignmentFlag.AlignHCenter
            )
            self.card_layout.addStretch(2)
            return

        for item in items:
            card = ItemCard(item, self._icon_for(item), self.scenes, self.card_host)
            card.toggled.connect(self.on_card_toggled)
            card.editRequested.connect(self.edit_item)
            card.deleteRequested.connect(self.delete_item)
            card.moveRequested.connect(self.move_item)
            card.sceneMoveRequested.connect(self.move_item_to_scene)
            self.card_layout.addWidget(card)
        self.card_layout.addStretch(1)

    def _build_empty_panel(self) -> QFrame:
        panel = QFrame()
        panel.setObjectName("emptyPanel")
        layout = QVBoxLayout(panel)
        layout.setSpacing(10)
        layout.setContentsMargins(30, 40, 30, 40)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        icon = QLabel()
        icon.setPixmap(make_app_icon().pixmap(58, 58))
        icon.setAlignment(Qt.AlignmentFlag.AlignCenter)

        title = QLabel("这个场景还是空的")
        title.setObjectName("emptyTitle")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)

        hint = QLabel("点下面的按钮添加程序，或把桌面快捷方式直接拖进窗口")
        hint.setObjectName("emptyHint")
        hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        hint.setWordWrap(True)

        btn = QPushButton("+  添加程序")
        btn.setObjectName("primarySmall")
        btn.setCursor(Qt.CursorShape.PointingHandCursor)
        btn.clicked.connect(self.add_item)

        layout.addWidget(icon, 0, Qt.AlignmentFlag.AlignHCenter)
        layout.addWidget(title)
        layout.addWidget(hint)
        layout.addSpacing(6)
        layout.addWidget(btn, 0, Qt.AlignmentFlag.AlignHCenter)
        return panel

    def update_footer(self):
        scene = self.current_scene()
        items = self.visible_items()
        enabled = [it for it in items if it.get("enabled", True)]
        running = self._launching or (self._worker is not None and self._worker.isRunning())

        label = f"启动「{scene['name']}」"
        if enabled:
            label += f" · {len(enabled)}"
        self.btn_start.setText(label)
        self.btn_start.setEnabled(bool(enabled) and not running)
        # 禁用状态下去掉渐变光晕，否则灰按钮外会拖一圈暗紫色的脏影
        self._start_shadow.setEnabled(bool(enabled) and not running)

        if items:
            self.sub_label.setText(
                f"v{appmeta.APP_VERSION} · {len(self.scenes)} 个场景 · 当前「{scene['name']}」有 {len(items)} 个程序"
            )
        else:
            self.sub_label.setText(f"v{appmeta.APP_VERSION} · {len(self.scenes)} 个场景 · 当前场景还没有程序")

        self.btn_add.setEnabled(not running)
        self.btn_close_all.setEnabled(not running)
        self.btn_settings.setEnabled(not running)
        self.btn_import.setEnabled(not running)
        self.btn_export.setEnabled(not running)
        self.btn_add_scene.setEnabled(not running)

    # ---------------------------------------------------- 场景操作
    def select_scene(self, scene_id: str):
        if scene_id == self.current_scene_id:
            return
        if not config.scene_by_id(self.scenes, scene_id):
            return
        self.current_scene_id = scene_id
        self.save()
        self.refresh_all()

    def add_scene(self):
        name, ok = QInputDialog.getText(self, "新建场景", "场景名称（例如：开播、下播、日常）：")
        if not ok:
            return
        name = (name or "").strip()
        if not name:
            QMessageBox.warning(self, "名称不能为空", "请给这个场景起个名字。")
            return
        scene = config.new_scene(name, index=len(self.scenes))
        self.scenes.append(scene)
        self.current_scene_id = scene["id"]
        self.save()
        self.refresh_all()
        self.set_status(f"已新建场景「{name}」，把程序加进来就行")

    def rename_scene(self, scene_id: str):
        scene = config.scene_by_id(self.scenes, scene_id)
        if not scene:
            return
        name, ok = QInputDialog.getText(self, "重命名场景", "新的名称：", text=scene["name"])
        if not ok:
            return
        name = (name or "").strip()
        if not name:
            return
        scene["name"] = name
        self.save()
        self.refresh_all()
        self.set_status(f"场景已重命名为「{name}」")

    def scene_menu(self, scene_id: str, global_pos):
        scene = config.scene_by_id(self.scenes, scene_id)
        if not scene:
            return
        menu = QMenu(self)
        act_rename = menu.addAction("重命名")
        act_left = menu.addAction("左移")
        act_right = menu.addAction("右移")
        menu.addSeparator()
        act_delete = menu.addAction("删除场景")
        chosen = menu.exec(global_pos)
        if chosen is None:
            return
        if chosen is act_rename:
            self.rename_scene(scene_id)
        elif chosen is act_left:
            self.move_scene(scene_id, -1)
        elif chosen is act_right:
            self.move_scene(scene_id, 1)
        elif chosen is act_delete:
            self.delete_scene(scene_id)

    def move_scene(self, scene_id: str, delta: int):
        index = next((i for i, s in enumerate(self.scenes) if s["id"] == scene_id), -1)
        if index < 0:
            return
        target = index + delta
        if not (0 <= target < len(self.scenes)):
            return
        self.scenes.insert(target, self.scenes.pop(index))
        self.save()
        self.refresh_all()

    def delete_scene(self, scene_id: str):
        scene = config.scene_by_id(self.scenes, scene_id)
        if not scene:
            return
        if len(self.scenes) <= 1:
            QMessageBox.information(
                self, "无法删除", "至少要保留一个场景。可以先新建一个场景，再删掉这个。"
            )
            return

        its = [it for it in self.items if it.get("scene") == scene_id]
        others = [s for s in self.scenes if s["id"] != scene_id]
        if its:
            box = QMessageBox(self)
            box.setWindowTitle("删除场景")
            box.setIcon(QMessageBox.Icon.Question)
            box.setText(f"「{scene['name']}」里还有 {len(its)} 个程序，怎么处理？")
            move_btn = box.addButton(f"移到「{others[0]['name']}」", QMessageBox.ButtonRole.AcceptRole)
            del_btn = box.addButton("连程序一起删除", QMessageBox.ButtonRole.DestructiveRole)
            box.addButton("取消", QMessageBox.ButtonRole.RejectRole)
            box.exec()
            if box.clickedButton() is move_btn:
                for it in its:
                    it["scene"] = others[0]["id"]
            elif box.clickedButton() is del_btn:
                self.items = [it for it in self.items if it.get("scene") != scene_id]
            else:
                return

        self.scenes = [s for s in self.scenes if s["id"] != scene_id]
        if self.current_scene_id == scene_id:
            self.current_scene_id = self.scenes[0]["id"]
        self.save()
        self.refresh_all()
        self.set_status(f"已删除场景「{scene['name']}」")

    # ---------------------------------------------------- 条目操作
    def _icon_for(self, item: dict) -> QIcon:
        target = launcher.clean_target(item.get("target"))
        key = target.lower()
        if key in self._icon_cache:
            return self._icon_cache[key]
        icon = QIcon()
        if target and not winutil.is_url(target) and os.path.exists(target):
            try:
                icon = self._icon_provider.icon(QFileInfo(target))
            except Exception:
                icon = QIcon()
        if icon.isNull():
            icon = self.style().standardIcon(QStyle.StandardPixmap.SP_FileIcon)
        self._icon_cache[key] = icon
        return icon

    def add_item(self):
        dialog = EditDialog(None, self.scenes, self.current_scene_id, self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            data = dialog.result_item()
            self.items.append(data)
            self.save()
            self.current_scene_id = data["scene"] or self.current_scene_id
            self.refresh_all()
            self.set_status(f"已添加「{data['name']}」")

    def edit_item(self, item_id: str):
        index = next((i for i, it in enumerate(self.items) if it.get("id") == item_id), -1)
        if index < 0:
            return
        dialog = EditDialog(self.items[index], self.scenes, self.current_scene_id, self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            data = dialog.result_item()
            self.items[index] = data
            self.save()
            self.current_scene_id = data["scene"] or self.current_scene_id
            self.refresh_all()
            self.set_status("已保存修改")

    def delete_item(self, item_id: str):
        index = next((i for i, it in enumerate(self.items) if it.get("id") == item_id), -1)
        if index < 0:
            return
        name = self.items[index].get("name") or "这个程序"
        if (
            QMessageBox.question(
                self,
                "确认删除",
                f"确定要把「{name}」从列表里删掉吗？（不会删除磁盘上的程序）",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            != QMessageBox.StandardButton.Yes
        ):
            return
        self.items.pop(index)
        self.save()
        self.refresh_all()
        self.set_status("已删除")

    def on_card_toggled(self, item_id: str, enabled: bool):
        item = next((it for it in self.items if it.get("id") == item_id), None)
        if not item:
            return
        item["enabled"] = enabled
        self.save()
        # 就地更新卡片状态，避免重建导致开关动画被打断
        for i in range(self.card_layout.count()):
            card = self.card_layout.itemAt(i).widget()
            if isinstance(card, ItemCard) and card.item.get("id") == item_id:
                card.apply_enabled(enabled)
                break
        self.refresh_scene_bar()
        self.update_footer()
        self.set_status(f"已{'启用' if enabled else '停用'}「{item.get('name')}」")

    def move_item(self, item_id: str, delta: int):
        visible = self.visible_items()
        ids = [it.get("id") for it in visible]
        if item_id not in ids:
            return
        index = ids.index(item_id)
        target = index + delta
        if not (0 <= target < len(visible)):
            return
        a, b = visible[index], visible[target]
        ia, ib = self.items.index(a), self.items.index(b)
        self.items[ia], self.items[ib] = self.items[ib], self.items[ia]
        self.save()
        self.refresh_cards()
        self.update_footer()

    def move_item_to_scene(self, item_id: str, scene_id: str):
        item = next((it for it in self.items if it.get("id") == item_id), None)
        scene = config.scene_by_id(self.scenes, scene_id)
        if not item or not scene:
            return
        item["scene"] = scene_id
        self.save()
        self.refresh_all()
        self.set_status(f"「{item.get('name')}」已移到「{scene['name']}」")

    def add_paths(self, paths: list[str]):
        added = 0
        for path in paths:
            path = os.path.normpath(path)
            if not os.path.exists(path):
                continue
            stem = os.path.splitext(os.path.basename(path.rstrip("\\/")))[0]
            self.items.append(config.new_item(stem or path, path, self.current_scene_id))
            added += 1
        if added:
            self.save()
            self.refresh_all()
            self.set_status(f"已添加 {added} 个程序，双击卡片可改名称和启动方式")

    # ---------------------------------------------------- 一键启动
    def on_hotkey_triggered(self):
        self.set_status("热键触发，正在启动…")
        self.on_start_clicked()

    def on_start_clicked(self):
        if self._launching or (self._worker is not None and self._worker.isRunning()):
            return
        items = [
            it
            for it in self.visible_items()
            if it.get("enabled", True) and launcher.clean_target(it.get("target"))
        ]
        if not items:
            QMessageBox.information(
                self,
                "没有可启动的程序",
                "当前场景里没有已启用且设置了路径的程序。",
            )
            return

        self._running_items = items
        self._failures = []
        self._session = []
        self._launching = True
        self.btn_cancel.show()
        self.set_status(f"准备启动 {len(items)} 个程序…")

        self._worker = LauncherWorker(items, self)
        self._worker.progress.connect(self.on_progress)
        self._worker.item_result.connect(self.on_item_result)
        self._worker.finished_all.connect(self.on_all_finished)
        self._worker.start()
        self.update_footer()

    def on_progress(self, index: int, total: int, name: str):
        self.set_status(f"正在启动 {index}/{total}：{name}")

    def on_item_result(self, index: int, success: bool, msg: str, pid):
        if not (0 <= index < len(self._running_items)):
            return
        item = self._running_items[index]
        name = item.get("name") or item.get("target") or "未命名"
        if success:
            if pid:
                self._session.append({"id": item.get("id"), "name": name, "pid": int(pid)})
        else:
            self._failures.append((name, msg))

    def on_cancel_clicked(self):
        if self._worker is not None and self._worker.isRunning():
            self._worker.cancel()
            self.set_status("已请求取消，正在停止…")

    def on_all_finished(self, ok_count: int, fail_count: int):
        self.btn_cancel.hide()
        self._worker = None
        self._launching = False
        config.save_session(self._session)
        self.update_footer()

        if fail_count == 0:
            self.set_status(f"全部完成：成功启动 {ok_count} 个程序")
        else:
            self.set_status(f"完成：成功 {ok_count} 个，失败 {fail_count} 个")

        if self._failures:
            box = QMessageBox(self)
            box.setWindowTitle("部分程序启动失败")
            box.setIcon(QMessageBox.Icon.Warning)
            box.setText(f"成功 {ok_count} 个，失败 {fail_count} 个。失败详情：")
            box.setInformativeText("\n".join(f"· {n}：{m}" for n, m in self._failures[:6]))
            if len(self._failures) > 6:
                box.setDetailedText("\n".join(f"{n}：{m}" for n, m in self._failures))
            box.addButton("知道了", QMessageBox.ButtonRole.AcceptRole)
            box.exec()

        if (
            self.settings.get("minimize_after_launch", True)
            and self.isVisible()
            and self.tray.isVisible()
        ):
            self.hide_to_tray()

    # ---------------------------------------------------- 全部关闭
    def on_close_all_clicked(self):
        entries = config.load_session().get("entries", [])
        if not entries:
            QMessageBox.information(
                self,
                "没有可关闭的程序",
                "没有记录到由本程序启动的进程。\n（通过一键启动拉起的程序才能被一键关闭）",
            )
            return
        ok_count, failures = launcher.close_pids(entries)
        if not failures:
            config.save_session([])
            self.set_status(f"已关闭 {ok_count} 个程序")
            return

        box = QMessageBox(self)
        box.setWindowTitle("部分程序关闭失败")
        box.setIcon(QMessageBox.Icon.Warning)
        box.setText(f"成功关闭 {ok_count} 个，{len(failures)} 个未关闭。")
        box.setInformativeText("\n".join(failures[:6]))
        box.setDetailedText("\n".join(failures))
        retry_btn = box.addButton("以管理员身份重试", QMessageBox.ButtonRole.AcceptRole)
        box.addButton("忽略", QMessageBox.ButtonRole.RejectRole)
        box.exec()
        if box.clickedButton() is retry_btn:
            ok, msg = winutil.relaunch_elevated("--kill-all")
            if ok:
                config.save_session([])
                self.set_status("已请求以管理员身份关闭，请在 UAC 弹窗点「是」")
            else:
                QMessageBox.warning(self, "提权失败", msg)

    # ---------------------------------------------------- 设置与热键
    def register_hotkey(self):
        if not self.settings.get("hotkey_enabled", True):
            self.hotkey.unregister()
            return
        ok, msg = self.hotkey.register(self.app, int(self.winId()), self.settings.get("hotkey") or "")
        if not ok:
            self.set_status(msg)
            QTimer.singleShot(
                200,
                lambda: QMessageBox.information(
                    self,
                    "全局热键未生效",
                    f"{msg}\n\n不影响其它功能，可在「设置」里换一个组合键。",
                ),
            )

    def open_settings(self):
        dialog = SettingsDialog(self.settings, self, on_check_update=self.check_update)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        values = dialog.values()
        autostart_ok, autostart_msg = winutil.set_autostart(bool(values.pop("autostart")))
        self.settings.update(values)
        self.save()
        self.register_hotkey()
        if autostart_ok:
            self.set_status("设置已保存")
        else:
            QMessageBox.warning(self, "开机自启设置失败", autostart_msg)

    # ---------------------------------------------------- 导入导出
    def export_config(self):
        if not self.items:
            QMessageBox.information(self, "没有内容", "列表是空的，先添加程序再导出。")
            return
        path, _ = QFileDialog.getSaveFileName(
            self,
            "导出配置",
            os.path.join(os.path.expanduser("~"), "启动器配置.json"),
            "JSON 文件 (*.json)",
        )
        if not path:
            return
        import json

        try:
            with open(path, "w", encoding="utf-8") as fh:
                json.dump(
                    {"scenes": self.scenes, "items": self.items, "settings": self.settings},
                    fh,
                    ensure_ascii=False,
                    indent=2,
                )
            self.set_status(f"已导出到 {path}")
        except OSError as exc:
            QMessageBox.warning(self, "导出失败", str(exc))

    def import_config(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "导入配置", os.path.expanduser("~"), "JSON 文件 (*.json)"
        )
        if not path:
            return
        import json

        try:
            with open(path, "r", encoding="utf-8") as fh:
                data = json.load(fh)
            raw_items = data.get("items") if isinstance(data, dict) else None
            if not isinstance(raw_items, list):
                raise ValueError("文件里没有 items 列表")
            raw_scenes = data.get("scenes") if isinstance(data, dict) else None
            scenes = []
            if isinstance(raw_scenes, list):
                for index, scene in enumerate(raw_scenes):
                    if isinstance(scene, dict):
                        scenes.append(config.normalize_scene(scene, index))
            if not scenes:
                scenes = [config.new_scene(config.DEFAULT_SCENE_NAME, index=0)]
            first_scene = scenes[0]["id"]
            items = [config.normalize_item(it, first_scene) for it in raw_items if isinstance(it, dict)]
            valid = {s["id"] for s in scenes}
            for it in items:
                if it["scene"] not in valid:
                    it["scene"] = first_scene
        except (OSError, ValueError) as exc:
            QMessageBox.warning(self, "导入失败", f"无法解析该文件：{exc}")
            return

        if (
            QMessageBox.question(
                self,
                "确认导入",
                f"将导入 {len(scenes)} 个场景、{len(items)} 个程序，是否替换当前内容？",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            != QMessageBox.StandardButton.Yes
        ):
            return
        self.scenes[:] = scenes
        self.items[:] = items
        self.current_scene_id = scenes[0]["id"]
        self.save()
        self.refresh_all()
        self.set_status(f"已导入 {len(items)} 个程序")

    # ---------------------------------------------------- 检查更新
    def _dialog_parent(self):
        """有模态窗口开着时，把提示框挂到它上面，否则会被压在后面点不到。"""
        return QApplication.activeModalWidget() or self

    def _clear_update_worker(self, worker):
        if self._update_worker is worker:
            self._update_worker = None

    def _clear_download_worker(self, worker):
        if self._download_worker is worker:
            self._download_worker = None

    def check_update(self, silent: bool = False):
        if self._update_worker is not None and self._update_worker.isRunning():
            return
        if not silent:
            self.set_status("正在检查更新…")
        worker = UpdateCheckWorker(self)
        self._update_worker = worker
        worker.found.connect(lambda release: self._on_update_found(release, silent))
        worker.failed.connect(lambda message: self._on_update_failed(message, silent))
        worker.finished.connect(lambda w=worker: self._clear_update_worker(w))
        worker.start()

    def _on_update_found(self, release: updater.ReleaseInfo, silent: bool):
        if not updater.is_newer(release.version):
            self.set_status(f"已是最新版本 v{appmeta.APP_VERSION}")
            if not silent:
                QMessageBox.information(
                    self._dialog_parent(),
                    "已是最新版本",
                    f"当前版本 v{appmeta.APP_VERSION}，GitHub 上最新是 v{release.version}。",
                )
            return

        self.set_status(f"发现新版本 v{release.version}")
        dialog = UpdateDialog(release, self._dialog_parent())
        choice = dialog.exec()
        if choice == UpdateDialog.UPDATE_NOW:
            self.start_update(release)
        elif choice == UpdateDialog.OPEN_PAGE:
            self._open_release_page(release)

    def _on_update_failed(self, message: str, silent: bool):
        # 自动检查失败不打扰：不弹窗，也不在状态栏留一行红字
        if silent:
            return
        self.set_status("检查更新失败")
        QMessageBox.warning(self._dialog_parent(), "检查更新失败", message)

    def _open_release_page(self, release: updater.ReleaseInfo | None = None):
        url = (release.page_url if release else "") or appmeta.RELEASES_URL
        QDesktopServices.openUrl(QUrl(url))

    def start_update(self, release: updater.ReleaseInfo):
        if not release.has_installer:
            self._open_release_page(release)
            return
        if self._download_worker is not None and self._download_worker.isRunning():
            return

        parent = self._dialog_parent()
        progress = QProgressDialog(f"正在下载 v{release.version}…", "取消", 0, 0, parent)
        progress.setWindowTitle("下载更新")
        progress.setWindowModality(Qt.WindowModality.WindowModal)
        progress.setMinimumDuration(0)
        progress.setMinimumWidth(400)
        progress.setAutoClose(False)
        progress.setAutoReset(False)

        worker = UpdateDownloadWorker(release, self)
        self._download_worker = worker

        def on_progress(done: int, total: int):
            if total > 0:
                progress.setMaximum(100)
                progress.setValue(min(100, int(done * 100 / total)))
                progress.setLabelText(
                    f"正在下载 v{release.version}…\n{done / 1048576:.1f} / {total / 1048576:.1f} MB"
                )
            else:
                progress.setLabelText(f"正在下载 v{release.version}…\n{done / 1048576:.1f} MB")

        def on_done(path: str):
            progress.reset()
            progress.close()
            self._clear_download_worker(worker)
            self._install_downloaded(release, path)

        def on_failed(message: str):
            progress.reset()
            progress.close()
            self._clear_download_worker(worker)
            if message == "已取消下载。":
                self.set_status("已取消更新")
                return
            self.set_status("更新下载失败")
            QMessageBox.warning(self._dialog_parent(), "下载失败", message)

        progress.canceled.connect(worker.cancel)
        worker.progress.connect(on_progress)
        worker.downloaded.connect(on_done)
        worker.failed.connect(on_failed)
        worker.start()
        progress.show()

    def _install_downloaded(self, release: updater.ReleaseInfo, path: str):
        parent = self._dialog_parent()
        if self._launching or (self._worker is not None and self._worker.isRunning()):
            QMessageBox.warning(parent, "稍后再更新", "正在启动程序，等这一轮启动完成后再更新。")
            return

        answer = QMessageBox.question(
            parent,
            "更新已下载",
            f"v{release.version} 已下载完成。\n\n"
            "点「是」后本程序会关闭并打开安装向导。\n"
            "场景和程序清单都存在安装目录里，覆盖安装不会丢。",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.Yes,
        )
        if answer != QMessageBox.StandardButton.Yes:
            self.set_status(f"v{release.version} 安装包已下载，可稍后再装")
            return

        try:
            updater.launch_installer(path)
        except updater.UpdateError as exc:
            QMessageBox.warning(parent, "无法启动安装程序", str(exc))
            return
        self.quit_app()

    # ---------------------------------------------------- 托盘与窗口
    def _on_tray_activated(self, reason):
        if reason in (
            QSystemTrayIcon.ActivationReason.DoubleClick,
            QSystemTrayIcon.ActivationReason.Trigger,
        ):
            self.show_main()

    def show_main(self):
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def hide_to_tray(self):
        self.hide()
        if not self._tray_tip_shown and self.tray.isVisible():
            self.tray.showMessage(
                APP_TITLE,
                "已最小化到托盘，双击图标可重新打开。",
                QSystemTrayIcon.MessageIcon.Information,
                2500,
            )
            self._tray_tip_shown = True

    def save(self):
        self.cfg["items"] = self.items
        self.cfg["scenes"] = self.scenes
        self.cfg["current_scene"] = self.current_scene_id
        ok, msg = config.save_config(self.cfg)
        if not ok:
            self.set_status(msg)

    def set_status(self, text: str):
        self.status_label.setText(text)

    # ---------------------------------------------------- 拖拽添加
    def dragEnterEvent(self, event):  # noqa: N802
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dropEvent(self, event):  # noqa: N802
        if event.mimeData().hasUrls():
            paths = [u.toLocalFile() for u in event.mimeData().urls() if u.isLocalFile()]
            paths = [p for p in paths if p]
            if paths:
                self.add_paths(paths)
                event.acceptProposedAction()

    def closeEvent(self, event):  # noqa: N802
        if self.settings.get("close_to_tray", False) and self.tray.isVisible():
            event.ignore()
            self.hide_to_tray()
            return
        self.quit_app()
        event.accept()

    def _stop_update_workers(self):
        """退出前把更新线程收干净，否则 QThread 还在跑就被销毁会崩。"""
        for worker in (self._update_worker, self._download_worker):
            if worker is None:
                continue
            if hasattr(worker, "cancel"):
                try:
                    worker.cancel()
                except Exception:
                    pass
            if worker.isRunning():
                worker.wait(1500)

    def quit_app(self):
        self._stop_update_workers()
        try:
            from PySide6.QtCore import QByteArray

            self.settings["window_geometry"] = bytes(self.saveGeometry().toBase64()).decode("ascii")
        except Exception:
            pass
        self.save()
        self.hotkey.dispose()
        self.tray.hide()
        self.app.quit()
