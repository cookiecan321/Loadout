"""程序图标：叠起的卡片。

设计意图：这个软件的核心是「把多个程序叠成一次点击」，所以图形不是播放键，
而是三张斜向叠起的卡片——不绑定任何行业，也能一眼看出「多个」。

实现要点：
    1. 设计稿用 100×100 逻辑单位描述，绘制时整体缩放，任意尺寸都出自同一份几何。
    2. 超大倍数绘制后再平滑缩回，避免小尺寸下的锯齿。
    3. 光学尺寸适配：≤24px 时把三层简化为两层并放大，
       因为三层在小尺寸下会挤成一条模糊的色带。真实图标的通行做法。

窗口图标、托盘图标、exe 文件图标都来自这里，改一处全局生效。
"""

from __future__ import annotations

import struct

from PySide6.QtCore import QBuffer, QIODevice, QRectF, Qt
from PySide6.QtGui import (
    QBrush,
    QColor,
    QIcon,
    QLinearGradient,
    QPainter,
    QPen,
    QPixmap,
)

CANVAS = 100.0
BASE_RADIUS = 24.0
BASE_FILL = "#0A0C13"
EDGE_COLOR = "#272C3F"
EDGE_WIDTH = 1.2

GRAD_FROM = "#9A8BFF"
GRAD_TO = "#3FA8FF"
SEP_WIDTH = 3.4  # 卡片之间的暗缝宽度，靠它在小尺寸下分层

# (左上角 x, y, 宽, 高, 圆角, 填充色)；填充色为 None 时使用渐变
CARDS_BIG = (
    (29.0, 16.0, 54.0, 32.0, 11.0, "#3D3178"),
    (23.0, 33.0, 54.0, 32.0, 11.0, "#5B4ACF"),
    (17.0, 50.0, 54.0, 32.0, 11.0, None),
)
CARDS_SMALL = (
    (28.0, 20.0, 56.0, 34.0, 12.0, "#5B4ACF"),
    (16.0, 46.0, 56.0, 34.0, 12.0, None),
)
SMALL_THRESHOLD = 24  # 小于等于这个边长时改用简化图形

ICO_SIZES = (16, 20, 24, 32, 40, 48, 64, 96, 128, 256)


def draw(size: int, supersample: int = 4) -> QPixmap:
    """按指定边长绘制图标。"""
    size = max(1, int(size))
    hi = size * max(1, supersample)
    pm = QPixmap(hi, hi)
    pm.fill(Qt.GlobalColor.transparent)

    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    p.scale(hi / CANVAS, hi / CANVAS)

    # 底：深墨圆角方块，让图标在浅色任务栏/资源管理器里也是完整的一块
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(BASE_FILL))
    p.drawRoundedRect(QRectF(0, 0, CANVAS, CANVAS), BASE_RADIUS, BASE_RADIUS)

    # 极细内描边，避免深色图标贴在纯黑背景上时失去轮廓
    pen = QPen(QColor(EDGE_COLOR))
    pen.setWidthF(EDGE_WIDTH)
    p.setPen(pen)
    p.setBrush(Qt.BrushStyle.NoBrush)
    inset = EDGE_WIDTH / 2
    p.drawRoundedRect(
        QRectF(inset, inset, CANVAS - EDGE_WIDTH, CANVAS - EDGE_WIDTH),
        BASE_RADIUS - inset,
        BASE_RADIUS - inset,
    )

    layout = CARDS_SMALL if size <= SMALL_THRESHOLD else CARDS_BIG

    # 从后往前画
    for x, y, w, h, radius, color in layout:
        rect = QRectF(x, y, w, h)
        if color is None:
            grad = QLinearGradient(rect.topLeft(), rect.bottomRight())
            grad.setColorAt(0.0, QColor(GRAD_FROM))
            grad.setColorAt(1.0, QColor(GRAD_TO))
            p.setBrush(QBrush(grad))
        else:
            p.setBrush(QColor(color))
        # 每张卡片描一道底色边：叠压处形成暗缝，
        # 小尺寸下层次靠这道缝而不是色差，缩到 16px 也不会糊成一片。
        sep = QPen(QColor(BASE_FILL))
        sep.setWidthF(SEP_WIDTH)
        sep.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        p.setPen(sep)
        p.drawRoundedRect(rect, radius, radius)
        p.setPen(Qt.PenStyle.NoPen)

    p.end()

    if hi == size:
        return pm
    return pm.scaled(
        size,
        size,
        Qt.AspectRatioMode.IgnoreAspectRatio,
        Qt.TransformationMode.SmoothTransformation,
    )


def make_app_icon() -> QIcon:
    """多尺寸 QIcon，交给窗口/托盘/任务栏自动挑选合适的分辨率。"""
    icon = QIcon()
    for size in (16, 20, 24, 32, 40, 48, 64, 128, 256):
        icon.addPixmap(draw(size))
    return icon


def _png_bytes(pixmap: QPixmap) -> bytes:
    buf = QBuffer()
    buf.open(QIODevice.OpenModeFlag.WriteOnly)
    if not pixmap.save(buf, "PNG"):
        raise RuntimeError("图标编码为 PNG 失败")
    return bytes(buf.data())


def write_ico(path: str, sizes: tuple[int, ...] = ICO_SIZES) -> str:
    """写出多尺寸 .ico（每个尺寸内嵌 PNG，Windows Vista 以上原生支持）。"""
    payload = [(s, _png_bytes(draw(s))) for s in sizes]

    header = struct.pack("<HHH", 0, 1, len(payload))  # 保留位, 类型=图标, 数量
    offset = 6 + 16 * len(payload)
    entries = []
    for size, data in payload:
        dim = 0 if size >= 256 else size  # 0 表示 256
        entries.append(
            struct.pack("<BBBBHHII", dim, dim, 0, 0, 1, 32, len(data), offset)
        )
        offset += len(data)

    with open(path, "wb") as fh:
        fh.write(header)
        for entry in entries:
            fh.write(entry)
        for _, data in payload:
            fh.write(data)
    return path


if __name__ == "__main__":
    import os
    import sys

    from PySide6.QtWidgets import QApplication

    app = QApplication(sys.argv)
    target = os.path.join(os.path.dirname(os.path.abspath(__file__)), "app.ico")
    write_ico(target)
    print("已生成", target, os.path.getsize(target) // 1024, "KB")
