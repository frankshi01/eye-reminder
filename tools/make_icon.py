# -*- coding: utf-8 -*-
"""生成应用图标：多尺寸 app.ico + 512px icon.png。

纯程序化绘制，不依赖 Pillow。运行：
    python tools/make_icon.py
"""

import os
import struct
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QBuffer, QByteArray, QRectF, Qt  # noqa: E402
from PySide6.QtGui import (  # noqa: E402
    QColor,
    QGuiApplication,
    QImage,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
)
from PySide6.QtCore import QPointF  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"
SIZES = [16, 24, 32, 48, 64, 128, 256]


def render(size: int) -> QImage:
    img = QImage(size, size, QImage.Format.Format_ARGB32_Premultiplied)
    img.fill(Qt.GlobalColor.transparent)

    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    s = float(size)

    # 背景：深色圆角方块
    grad = QLinearGradient(0, 0, 0, s)
    grad.setColorAt(0.0, QColor("#2c364d"))
    grad.setColorAt(1.0, QColor("#151c2b"))
    bg = QPainterPath()
    bg.addRoundedRect(QRectF(0, 0, s, s), s * 0.24, s * 0.24)
    p.fillPath(bg, grad)

    # 绿色进度环（缺口朝右上，暗示倒计时）
    ring_pen = QPen(QColor("#22c55e"), max(1.0, s * 0.085))
    ring_pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    p.setPen(ring_pen)
    m = s * 0.155
    p.drawArc(QRectF(m, m, s - 2 * m, s - 2 * m), 55 * 16, 290 * 16)

    # 中间的眼睛
    cy = s * 0.52
    half_w = s * 0.235
    half_h = s * 0.145
    cx = s * 0.5

    eye = QPainterPath()
    eye.moveTo(cx - half_w, cy)
    eye.quadTo(cx, cy - half_h * 2.1, cx + half_w, cy)
    eye.quadTo(cx, cy + half_h * 2.1, cx - half_w, cy)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor("#f8fafc"))
    p.drawPath(eye)

    # 瞳孔
    p.setBrush(QColor("#151c2b"))
    pupil_r = s * 0.088
    p.drawEllipse(QRectF(cx - pupil_r, cy - pupil_r, pupil_r * 2, pupil_r * 2))

    # 高光
    if size >= 32:
        p.setBrush(QColor("#22c55e"))
        hl = s * 0.030
        p.drawEllipse(QPointF(cx - pupil_r * 0.42, cy - pupil_r * 0.45), hl, hl)

    p.end()
    return img


def png_bytes(img: QImage) -> bytes:
    ba = QByteArray()
    buf = QBuffer(ba)
    buf.open(QBuffer.OpenModeFlag.WriteOnly)
    img.save(buf, "PNG")
    buf.close()
    return bytes(ba)


def save_ico(images, path: Path) -> None:
    count = len(images)
    header = struct.pack("<HHH", 0, 1, count)
    entries = b""
    payload = b""
    offset = 6 + 16 * count
    for img in images:
        data = png_bytes(img)
        w = 0 if img.width() >= 256 else img.width()
        h = 0 if img.height() >= 256 else img.height()
        entries += struct.pack("<BBBBHHII", w, h, 0, 0, 1, 32, len(data), offset)
        offset += len(data)
        payload += data
    path.write_bytes(header + entries + payload)


def main() -> int:
    ASSETS.mkdir(parents=True, exist_ok=True)
    QGuiApplication(sys.argv)

    images = [render(sz) for sz in SIZES]
    ico_path = ASSETS / "app.ico"
    save_ico(images, ico_path)

    render(512).save(str(ASSETS / "icon.png"), "PNG")

    for sz in SIZES:
        render(sz).save(str(ASSETS / f"icon_{sz}.png"), "PNG")

    print(f"ico  -> {ico_path} ({ico_path.stat().st_size} bytes, {len(images)} sizes)")
    print(f"png  -> {ASSETS / 'icon.png'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
