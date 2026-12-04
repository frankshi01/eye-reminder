# -*- coding: utf-8 -*-
"""
EyeReminder — 多任务提醒器

一个轻量的 Windows 桌面提醒工具：
  * 护眼定时器：20-20-20 规则，每 20 分钟提醒远眺
  * 喝水定时器：按你设定的间隔提醒补水
  * 事项卡：可自行编辑的备忘清单
  * 深色 / 浅色主题，计时结束时任务栏闪烁 + 托盘通知

技术栈：Python 3 + PySide6，无其它运行时依赖。
许可证：MIT
"""

import math
import os
import sys
import time
from pathlib import Path

# 界面字体：可用环境变量覆盖，方便换字体预览
UI_FONT = os.environ.get("EYE_UI_FONT", "Microsoft YaHei")
NUM_FONT = os.environ.get("EYE_NUM_FONT", "Consolas")
TITLE_FONT = os.environ.get("EYE_TITLE_FONT", "")

from PySide6.QtCore import (QEasingCurve, QEvent, QSettings, QPointF, QRectF, QSize,
                            Qt, QTimer, QVariantAnimation, Signal)
from PySide6.QtGui import (
    QBrush,
    QColor,
    QCursor,
    QFont,
    QFontMetricsF,
    QIcon,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPalette,
    QPen,
    QPixmap,
    QRadialGradient,
)
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QGraphicsDropShadowEffect,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QMenu,
    QPushButton,
    QSystemTrayIcon,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

APP_NAME = "EyeReminder"
RING_RADIUS = 62        # 圆环半径（逻辑像素）
APP_TITLE = "多任务提醒器"
ORG_NAME = "EyeReminder"
VERSION = "1.0.0"

DEFAULT_NOTE = (
    "• 用眼 20 分钟，远眺 6 米外 20 秒\n"
    "• 每日饮水 1500-2000 ml\n"
    "• 每小时起身活动 2-3 分钟"
)


# ---------------------------------------------------------------- 资源定位

def resource_path(rel: str) -> str:
    """兼容源码运行、PyInstaller onedir/onefile 三种情况。"""
    base = getattr(sys, "_MEIPASS", None)
    if base:
        candidate = Path(base) / rel
        if candidate.exists():
            return str(candidate)
    return str(Path(__file__).resolve().parent / rel)


# ---------------------------------------------------------------- 任务栏闪烁

FLASH_SUPPORT = False
if sys.platform == "win32":
    import ctypes
    from ctypes import wintypes

    user32 = ctypes.WinDLL("user32", use_last_error=True)

    class FLASHWINFO(ctypes.Structure):
        _fields_ = [
            ("cbSize", wintypes.UINT),
            ("hwnd", wintypes.HWND),
            ("dwFlags", wintypes.DWORD),
            ("uCount", wintypes.UINT),
            ("dwTimeout", wintypes.DWORD),
        ]

    FLASHW_TRAY = 0x00000002
    FLASHW_TIMERNOFG = 0x0000000C
    FLASH_SUPPORT = True


def flash_window(hwnd: int) -> None:
    if not FLASH_SUPPORT or not hwnd:
        return
    info = FLASHWINFO()
    info.cbSize = ctypes.sizeof(FLASHWINFO)
    info.hwnd = hwnd
    info.dwFlags = FLASHW_TRAY | FLASHW_TIMERNOFG
    info.uCount = 5
    info.dwTimeout = 0
    user32.FlashWindowEx(ctypes.byref(info))


# ---------------------------------------------------------------- 主题

CARD_BG = "#0f2a33"
WINDOW_BG = "#0a1720"

THEMES = {
    "dark": {
        # 水晶（午夜冰晶）：深青底 + 冰蓝高光 + 极淡冰边
        "window": "#0a1720",
        "window_top": "#17414f",
        "window_bottom": "#081119",
        "title": "#ecf9ff",
        "note_card": "#12303c",
        "note_card_top": "#153645",
        "note_card_bottom": "#0e2833",
        "note_title": "#ecf9ff",
        "note_text": "#a8c5d2",
        "eye_card": "#0f2a33",
        "water_card": "#0e2b38",
        "card_title": "#ecf9ff",
        "card_border": "rgba(140, 215, 235, 40)",
        "panel_rim_top": "rgba(226, 252, 255, 172)",
        "panel_rim_bottom": "rgba(0, 0, 0, 208)",
        "panel_inner_top": "rgba(0, 0, 0, 92)",
        "panel_inner_bottom": "rgba(205, 250, 255, 140)",
        "panel_gloss": 84,
        "panel_shade": 112,
        "panel_shade_color": "rgba(0, 0, 0, 255)",
        "card_border_top": "rgba(190, 240, 255, 78)",
        "time": "#ffffff",
        "time_bottom": "#63c8dd",
        "text_shadow": "rgba(0, 0, 0, 190)",
        "text_highlight": "rgba(200, 245, 255, 95)",
        "text_extrude": "rgba(4, 32, 42, 215)",
        "text_gloss": 46,
        "text_soft": 3,
        "unit": "#7fa6b5",
        "track": "#1c3f4b",
        "eye_ring": "#7cf0d5",
        "eye_btn": "#7cf0d5",
        "eye_btn_text": "#06302a",
        "water_ring": "#8ed6ff",
        "water_btn": "#8ed6ff",
        "water_btn_text": "#062b3d",
        "dialog_bg": "#0f2733",
        "dialog_text": "#e6f6fb",
        "input_bg": "#0a1c24",
        "input_border": "#23505f",
        "dialog_ok": "#7cf0d5",
        "dialog_ok_text": "#06302a",
        "switch_on": "#7cf0d5",
        "switch_off": "#23424e",
        "switch_knob": "#dff2ff",
        "switch_label": "#7fa6b5",
        # 原生标题栏（Win11 DWM）：跟窗口底色连成一片，字用冰蓝
        "titlebar_bg": "#0d2029",
        "titlebar_text": "#cfeaf5",
        "titlebar_border": "#1a404d",
    },
    "light": {
        # 水晶（晨露水晶）：霜白底 + 薄荷水蓝 + 淡青描边
        "window": "#f4fbfd",
        "window_top": "#ffffff",
        "window_bottom": "#dcecf4",
        "title": "#1f4a58",
        "note_card": "#ffffff",
        "note_card_top": "#ffffff",
        "note_card_bottom": "#e7f5fa",
        "note_title": "#1f4a58",
        "note_text": "#4a6a76",
        "eye_card": "#eefaf6",
        "water_card": "#e9f5fc",
        "card_title": "#1f4a58",
        "card_border": "rgba(90, 150, 170, 60)",
        "panel_rim_top": "rgba(255, 255, 255, 255)",
        "panel_rim_bottom": "rgba(86, 144, 170, 255)",
        "panel_inner_top": "rgba(126, 180, 202, 46)",
        "panel_inner_bottom": "rgba(255, 255, 255, 255)",
        
        "panel_gloss": 68,
        "panel_shade": 104,
        "panel_shade_color": "rgba(78, 142, 170, 255)",
        "card_border_top": "rgba(120, 200, 225, 110)",
        "time": "#1b4d5e",
        "time_bottom": "#08222c",
        "text_shadow": "rgba(35, 95, 118, 62)",
        "text_highlight": "rgba(255, 255, 255, 120)",
        "text_extrude": "rgba(15, 58, 74, 188)",
        "text_gloss": 26,
        "text_soft": 2,
        "unit": "#7ba3b1",
        "track": "#d3e7ee",
        "eye_ring": "#2fb59a",
        "eye_btn": "#b5ecdf",
        "eye_btn_text": "#10544a",
        "water_ring": "#4fa9d9",
        "water_btn": "#bfe3f8",
        "water_btn_text": "#0d4a68",
        "dialog_bg": "#ffffff",
        "dialog_text": "#1f4a58",
        "input_bg": "#f6fcfe",
        "input_border": "#cbe4ed",
        "dialog_ok": "#2fb59a",
        "dialog_ok_text": "#ffffff",
        "switch_on": "#2fb59a",
        "switch_off": "#cde0e7",
        "switch_knob": "#dff2ff",
        "switch_label": "#7ba3b1",
        # 原生标题栏（Win11 DWM）：霜白底 + 深青字
        "titlebar_bg": "#f2fafc",
        "titlebar_text": "#1f4a58",
        "titlebar_border": "#cbe4ed",
    },
}


# ---------------------------------------------------------------- 控件

class EmbossLabel(QLabel):
    """自绘立体字：上方高光 + 下方暗影 + 可选竖向渐变填充。

    字体、字重、对齐方式完全沿用 QLabel 的设置，只接管绘制，
    因此控件尺寸与布局位置与普通 QLabel 一致。
    """

    def __init__(self, text="", parent=None, gradient=False):
        super().__init__(text, parent)
        self._gradient = gradient
        self._fill_top = "#ffffff"
        self._fill_bottom = "#ffffff"
        self._shadow = QColor(0, 0, 0, 150)
        self._highlight = QColor(255, 255, 255, 55)
        self._extrude = QColor(4, 30, 40, 235)
        self._soft = 3
        self._gloss = 70
        self._glow = None
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)

        # 悬停：整体上浮一点 + 落影加深 + 一道白光从左扫到右
        self._hover = 0.0
        self._shine = -1.0
        self.setMouseTracking(True)
        self._hover_anim = QVariantAnimation(self)
        self._hover_anim.setDuration(150)
        self._hover_anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._hover_anim.valueChanged.connect(self._on_hover_step)
        self._shine_anim = QVariantAnimation(self)
        self._shine_anim.setDuration(620)
        self._shine_anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._shine_anim.valueChanged.connect(self._on_shine_step)
        self._shine_anim.finished.connect(self._on_shine_done)

    # -- 悬停动画 --------------------------------------------------

    def _on_hover_step(self, value) -> None:
        self._hover = float(value)
        self.update()

    def _on_shine_step(self, value) -> None:
        self._shine = float(value)
        self.update()

    def _on_shine_done(self) -> None:
        self._shine = -1.0
        self.update()

    def _run(self, anim, start, end) -> None:
        anim.stop()
        anim.setStartValue(float(start))
        anim.setEndValue(float(end))
        anim.start()

    def enterEvent(self, event):
        self._run(self._hover_anim, self._hover, 1.0)
        self._shine = 0.0
        self._run(self._shine_anim, 0.0, 1.0)
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._run(self._hover_anim, self._hover, 0.0)
        self._shine_anim.stop()
        self._shine = -1.0
        self.update()
        super().leaveEvent(event)

    def set_emboss_colors(self, fill_top, fill_bottom, shadow, highlight, glow=None,
                          extrude=None, soft=3, gloss=70) -> None:
        self._fill_top = fill_top
        self._fill_bottom = fill_bottom
        self._shadow = parse_color(shadow)
        self._highlight = parse_color(highlight)
        if extrude:
            self._extrude = parse_color(extrude)
        self._soft = soft
        self._gloss = gloss
        self._glow = parse_color(glow) if glow else None
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        # WA_TranslucentBackground 下 Qt 不会替控件擦背景，必须自己清。
        # 否则 DPI/缩放变化导致字位或字号变化时，旧字形会留在原地形成重影。
        painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_Source)
        painter.fillRect(self.rect(), Qt.GlobalColor.transparent)
        painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceOver)

        text = self.text()
        if not text:
            return

        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.TextAntialiasing)

        fm = QFontMetricsF(self.font())
        rect = self.contentsRect()

        width = fm.horizontalAdvance(text)
        align = self.alignment()
        if align & Qt.AlignmentFlag.AlignHCenter:
            x = rect.left() + (rect.width() - width) / 2.0
        elif align & Qt.AlignmentFlag.AlignRight:
            x = rect.left() + rect.width() - width
        else:
            x = float(rect.left())

        y = rect.top() + (rect.height() - fm.height()) / 2.0 + fm.ascent()
        if y - fm.ascent() < rect.top():
            y = rect.top() + fm.ascent()
        if y + fm.descent() > rect.bottom():
            y = rect.bottom() - fm.descent()

        path = QPainterPath()
        path.addText(QPointF(x, y), self.font(), text)

        # 悬停整体上浮 3px。上浮量受字形上方留白限制：留白太小的小字会自动少抬一点，
        # 免得笔画顶到控件上沿被切平（卡片标题留白只有 3.4px）。
        if self._hover > 0.0:
            headroom = path.boundingRect().top() - rect.top()
            lift = min(3.0, max(0.0, headroom - 0.8)) * self._hover
            painter.translate(0.0, -lift)

        if self._glow is not None:
            halo = QColor(self._glow)
            halo.setAlpha(40)
            pen = QPen(halo, 6.0)
            pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
            painter.strokePath(path, pen)

        # 立体效果只给大字号（标题、计时数字）：1 像素实体侧面 + 多层低透明偏移
        # 模拟柔和落影，再加一圈只在外侧可见的受光/背光边。小字号只留极淡一层，
        # 免得笔画糊成一团。
        point = self.font().pointSizeF() or 12.0
        deep = 1.0 + 0.9 * self._hover
        if point >= 16.0:
            painter.save()
            painter.translate(0, 1)
            painter.fillPath(path, self._extrude)
            painter.restore()

            if self._soft >= 3:
                layers = ((2, 0.55), (3, 0.32), (4, 0.18))
            else:
                layers = ((1.6, 0.42), (2.8, 0.18))
            for dy, factor in layers:
                soft = QColor(self._shadow)
                soft.setAlpha(max(6, min(255, int(self._shadow.alpha() * factor * deep))))
                painter.save()
                painter.translate(0, dy)
                painter.fillPath(path, soft)
                painter.restore()

            painter.save()
            painter.translate(0, -1)
            lit = QColor(self._highlight)
            lit.setAlpha(min(255, int(lit.alpha() * (1.0 + 0.6 * self._hover))))
            painter.fillPath(path, lit)
            painter.restore()
        else:
            soft = QColor(self._shadow)
            soft.setAlpha(max(4, min(255, int(self._shadow.alpha() * 0.28 * deep))))
            painter.save()
            painter.translate(0, 1)
            painter.fillPath(path, soft)
            painter.restore()

        # 悬停时颜色本身也往白色偏一点，比只叠加高光更容易看出来
        white = QColor(255, 255, 255)
        lit_top = mix_color(QColor(self._fill_top), white, 0.06 * self._hover)
        lit_bottom = mix_color(QColor(self._fill_bottom), white, 0.06 * self._hover)
        if self._gradient and self._fill_top != self._fill_bottom:
            grad = QLinearGradient(0.0, y - fm.ascent(), 0.0, y + fm.descent())
            grad.setColorAt(0.0, lit_top)
            grad.setColorAt(0.52, lit_top)
            grad.setColorAt(1.0, lit_bottom)
            painter.fillPath(path, QBrush(grad))
        else:
            painter.fillPath(path, lit_top)

        # 水晶光膜：只在字形内部，上半部一道白色反光，制造通透感
        if self._gloss > 0 and point >= 16.0:
            top_y = y - fm.ascent()
            painter.save()
            painter.setClipPath(path)
            gloss = QLinearGradient(0.0, top_y, 0.0, top_y + fm.height() * 0.62)
            shine = QColor(255, 255, 255, self._gloss)
            shine_end = QColor(255, 255, 255, 0)
            gloss.setColorAt(0.0, shine)
            gloss.setColorAt(0.42, shine_end)
            gloss.setColorAt(1.0, shine_end)
            painter.fillRect(rect, QBrush(gloss))
            painter.restore()

        # 悬停扫光：一道窄白光带横穿字形，只在笔画内部可见
        if self._shine >= 0.0:
            span = max(34.0, width * 0.26)
            band_x = x - span + self._shine * (width + span * 2.0)
            band = QLinearGradient(band_x, 0.0, band_x + span, 0.0)
            peak = 235 if point >= 16.0 else 168
            band.setColorAt(0.0, QColor(255, 255, 255, 0))
            band.setColorAt(0.5, QColor(255, 255, 255, peak))
            band.setColorAt(1.0, QColor(255, 255, 255, 0))
            painter.save()
            painter.setClipPath(path)
            painter.fillRect(rect, QBrush(band))
            painter.restore()


class TintLabel(QLabel):
    """普通文字（正文、小标签）：悬停时颜色平滑提亮。

    QSS 没有 transition，这里用 QVariantAnimation 逐帧改调色板颜色，
    只触发重绘、不触发重新排版，行高和折行位置都不会抖动。
    """

    def __init__(self, text="", parent=None):
        super().__init__(text, parent)
        self._base = QColor("#a8c5d2")
        self._hover_color = QColor("#ecf9ff")
        self._k = 0.0
        self.setMouseTracking(True)
        self._anim = QVariantAnimation(self)
        self._anim.setDuration(160)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._anim.valueChanged.connect(self._step)

    def set_tint(self, base, hover) -> None:
        self._base = parse_color(base)
        self._hover_color = parse_color(hover)
        self._apply(self._k)

    def _step(self, value) -> None:
        self._k = float(value)
        self._apply(self._k)

    def _apply(self, k: float) -> None:
        pal = self.palette()
        pal.setColor(QPalette.ColorRole.WindowText, mix_color(self._base, self._hover_color, k))
        pal.setColor(QPalette.ColorRole.Text, mix_color(self._base, self._hover_color, k))
        self.setPalette(pal)

    def _run(self, end) -> None:
        self._anim.stop()
        self._anim.setStartValue(self._k)
        self._anim.setEndValue(float(end))
        self._anim.start()

    def enterEvent(self, event):
        self._run(1.0)
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._run(0.0)
        super().leaveEvent(event)


class TintButton(QPushButton):
    """按钮：悬停时底色、字色逐帧插值，比 QSS 的瞬间跳变柔和。"""

    def __init__(self, text="", parent=None):
        super().__init__(text, parent)
        self._base_bg = QColor(0, 0, 0, 0)
        self._hover_bg = QColor(255, 255, 255, 18)
        self._base_fg = QColor("#ffffff")
        self._hover_fg = QColor("#ffffff")
        self._radius = 8
        self._font_size = 11
        self._k = 0.0
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self._anim = QVariantAnimation(self)
        self._anim.setDuration(140)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._anim.valueChanged.connect(self._step)

    def set_tint(self, base_bg, hover_bg, base_fg, hover_fg,
                 radius=8, font_size=11) -> None:
        self._base_bg = parse_color(base_bg)
        self._hover_bg = parse_color(hover_bg)
        self._base_fg = parse_color(base_fg)
        self._hover_fg = parse_color(hover_fg)
        self._radius = radius
        self._font_size = font_size
        self._apply(self._k)

    def _step(self, value) -> None:
        self._k = float(value)
        self._apply(self._k)

    def _apply(self, k: float) -> None:
        bg = css_rgba(mix_color(self._base_bg, self._hover_bg, k))
        fg = css_rgba(mix_color(self._base_fg, self._hover_fg, k))
        self.setStyleSheet(
            f"QPushButton{{background:{bg};border:none;border-radius:{self._radius}px;"
            f'color:{fg};font-size:{self._font_size}px;font-family:"{UI_FONT}";}}'
        )

    def _run(self, end) -> None:
        self._anim.stop()
        self._anim.setStartValue(self._k)
        self._anim.setEndValue(float(end))
        self._anim.start()

    def enterEvent(self, event):
        if self.isEnabled():
            self._run(1.0)
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._run(0.0)
        super().leaveEvent(event)


def _ellipse_path(x, y, w, h) -> QPainterPath:
    """圆形裁剪路径（QPainterPath 没有直接 addEllipse 的几何版本）。"""
    p = QPainterPath()
    p.addEllipse(QRectF(x, y, w, h))
    return p


class ToggleSwitch(QWidget):
    """右上角的明暗模式开关：水晶凹槽 + 玻璃珠旋钮。"""

    toggled = Signal(bool)

    def __init__(self, checked=True, parent=None):
        super().__init__(parent)
        self._checked = checked
        self.setFixedSize(46, 24)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover, True)
        self.track_on = QColor("#7cf0d5")
        self.track_off = QColor("#23424e")
        self.knob = QColor("#ffffff")

        # 悬停微亮 + 珠子上浮；切换时珠子滑过去，节奏和文字控件的悬停一致
        self._hover = 0.0
        self._slide = 1.0 if checked else 0.0
        self._hover_anim = QVariantAnimation(self)
        self._hover_anim.setDuration(150)
        self._hover_anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._hover_anim.valueChanged.connect(self._on_hover_step)
        self._slide_anim = QVariantAnimation(self)
        self._slide_anim.setDuration(170)
        self._slide_anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._slide_anim.valueChanged.connect(self._on_slide_step)

    def isChecked(self) -> bool:
        return self._checked

    def setChecked(self, value: bool) -> None:
        if self._checked == value:
            return
        self._checked = value
        self._run(self._slide_anim, 1.0 if value else 0.0)
        self.toggled.emit(value)

    def set_colors(self, on_color, off_color, knob_color="#ffffff") -> None:
        self.track_on = QColor(on_color)
        self.track_off = QColor(off_color)
        self.knob = QColor(knob_color)
        self.update()

    # ---- 动画 ----
    def _run(self, anim, target) -> None:
        anim.stop()
        anim.setStartValue(float(anim.currentValue()) if anim.currentValue() is not None else 0.0)
        anim.setEndValue(target)
        anim.start()

    def _on_hover_step(self, value) -> None:
        self._hover = float(value)
        self.update()

    def _on_slide_step(self, value) -> None:
        self._slide = float(value)
        self.update()

    def enterEvent(self, event):
        if self.isEnabled():
            self._run(self._hover_anim, 1.0)
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._run(self._hover_anim, 0.0)
        super().leaveEvent(event)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.setChecked(not self._checked)

    # ---- 绘制 ----
    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = float(self.width()), float(self.height())
        # 轨道内缩 1.5px，留出棱边和外发光的空间，尺寸本身不变
        track = QRectF(1.5, 1.5, w - 3.0, h - 3.0)
        rad = track.height() / 2.0
        on = self._checked
        hover = self._hover

        base = QColor(self.track_on if on else self.track_off)
        if hover > 0.0:
            base = mix_color(base, QColor(255, 255, 255), 0.12 * hover)

        path = QPainterPath()
        path.addRoundedRect(track, rad, rad)

        # 1. 开启时槽底透出的环形荧光（贴着棱边往内渗，不出控件边界）
        if on:
            glow = QColor(self.track_on)
            for grow, alpha in ((1.2, 30), (2.2, 18), (3.2, 10)):
                glow.setAlpha(min(255, int(alpha * (1.0 + 0.6 * hover))))
                pen = QPen(glow, 2.0)
                painter.setPen(pen)
                painter.setBrush(Qt.BrushStyle.NoBrush)
                painter.drawRoundedRect(track.adjusted(-grow, -grow, grow, grow),
                                        rad + grow, rad + grow)

        # 2. 槽体：上亮下暗的竖向渐变，像一块被磨出弧面的玻璃
        body = QLinearGradient(0.0, track.top(), 0.0, track.bottom())
        body.setColorAt(0.0, base.lighter(116))
        body.setColorAt(0.5, base)
        body.setColorAt(1.0, base.darker(120))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(body))
        painter.drawPath(path)

        # 3. 槽内：顶部内阴影（凹陷感）+ 底部内反光（玻璃厚度）
        painter.save()
        painter.setClipPath(path)
        inner = QLinearGradient(0.0, track.top(), 0.0, track.top() + track.height() * 0.85)
        dark = QColor(0, 0, 0, 96 if on else 108)
        clear = QColor(0, 0, 0, 0)
        inner.setColorAt(0.0, dark)
        inner.setColorAt(0.55, clear)
        inner.setColorAt(1.0, clear)
        painter.fillRect(track, QBrush(inner))

        bounce = QLinearGradient(0.0, track.top() + track.height() * 0.5, 0.0, track.bottom())
        bounce.setColorAt(0.0, QColor(255, 255, 255, 0))
        bounce.setColorAt(1.0, QColor(255, 255, 255, 46 if on else 66))
        painter.fillRect(track.adjusted(0, track.height() * 0.5, 0, 0), QBrush(bounce))
        painter.restore()

        # 4. 棱边：上缘受光、下缘背光的一像素玻璃边
        edge = QLinearGradient(0.0, track.top(), 0.0, track.bottom())
        edge.setColorAt(0.0, QColor(255, 255, 255, 168 if on else 120))
        edge.setColorAt(0.5, QColor(255, 255, 255, 46))
        edge.setColorAt(1.0, QColor(0, 0, 0, 74 if on else 92))
        pen = QPen(QBrush(edge), 1.0)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawRoundedRect(track.adjusted(0.5, 0.5, -0.5, -0.5), rad - 0.5, rad - 0.5)

        # 5. 旋钮：位置随切换滑动，悬停时整体抬起 0.6px
        d = track.height() - 4.0
        x0 = track.left() + 2.0
        x1 = track.right() - 2.0 - d
        kx = x0 + (x1 - x0) * self._slide
        ky = track.top() + 2.0 - 0.6 * hover
        kc = QPointF(kx + d / 2.0, ky + d / 2.0)

        # 5a. 珠子压在槽里的投影：只落在下半圈，形成“嵌进凹槽”的接触阴影
        painter.save()
        painter.setClipRect(QRectF(track.left(), ky + d * 0.34, track.width(), track.height()))
        painter.setPen(Qt.PenStyle.NoPen)
        for grow, alpha in ((1.6, 30), (0.9, 40), (0.2, 52)):
            painter.setBrush(QColor(0, 0, 0, alpha))
            painter.drawEllipse(QRectF(kx - grow, ky + 1.7 - grow, d + grow * 2.0, d + grow * 2.0))
        painter.restore()

        # 5b. 珠体：左上受光的玻璃球，底缘压暗出体积
        knob_base = QColor(self.knob)
        # 珠子是玻璃不是实心球：先让槽色透进来一点，再压暗出阴面
        tint = mix_color(knob_base, base, 0.34)
        shade = mix_color(tint, QColor(124, 156, 170), 0.46)
        sphere = QRadialGradient(kc.x() - d * 0.24, kc.y() - d * 0.32, d * 1.18)
        sphere.setColorAt(0.0, mix_color(knob_base, QColor(255, 255, 255), 0.70))
        sphere.setColorAt(0.40, tint)
        sphere.setColorAt(0.74, mix_color(tint, shade, 0.46))
        sphere.setColorAt(1.0, shade)
        painter.setBrush(QBrush(sphere))
        painter.drawEllipse(QRectF(kx, ky, d, d))

        ball = _ellipse_path(kx, ky, d, d)

        # 5c. 球内：底缘加重阴影 + 下半部一圈回弹光（玻璃球坐在亮槽上透出的反光）
        painter.save()
        painter.setClipPath(ball)
        low = QLinearGradient(0.0, ky + d * 0.42, 0.0, ky + d)
        low.setColorAt(0.0, QColor(shade.red(), shade.green(), shade.blue(), 0))
        low.setColorAt(1.0, QColor(base.red(), base.green(), base.blue(), 96))
        painter.fillRect(QRectF(kx, ky + d * 0.42, d, d * 0.58), QBrush(low))

        rfl = QRadialGradient(kc.x(), ky + d * 1.02, d * 0.72)
        rfl.setColorAt(0.0, QColor(255, 255, 255, 150 if on else 120))
        rfl.setColorAt(1.0, QColor(255, 255, 255, 0))
        painter.setBrush(QBrush(rfl))
        painter.drawEllipse(QRectF(kx - d * 0.15, ky + d * 0.42, d * 1.3, d * 1.1))
        painter.restore()

        # 5d. 珠体棱线：上缘受光、下缘背光的一像素玻璃边
        rim = QLinearGradient(0.0, ky, 0.0, ky + d)
        rim.setColorAt(0.0, QColor(255, 255, 255, 235))
        rim.setColorAt(0.45, QColor(255, 255, 255, 90))
        rim.setColorAt(1.0, QColor(60, 96, 110, 90))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(QBrush(rim), 1.0))
        painter.drawEllipse(QRectF(kx + 0.5, ky + 0.5, d - 1.0, d - 1.0))

        # 5e. 高光点：偏左上的小亮斑，玻璃珠的点睛
        painter.setPen(Qt.PenStyle.NoPen)
        spec = QRadialGradient(kx + d * 0.34, ky + d * 0.30, d * 0.30)
        spec.setColorAt(0.0, QColor(255, 255, 255, 245))
        spec.setColorAt(0.5, QColor(255, 255, 255, 150))
        spec.setColorAt(1.0, QColor(255, 255, 255, 0))
        painter.setBrush(QBrush(spec))
        painter.drawEllipse(QRectF(kx + d * 0.14, ky + d * 0.10, d * 0.40, d * 0.36))


class RingWidget(QWidget):
    """圆环进度 + 时间文本 + 主按钮。"""

    def __init__(self, ring_color, btn_color, parent=None):
        super().__init__(parent)
        self.ring_color = QColor(ring_color)
        self.card_bg = CARD_BG
        self.track_color = QColor("#1c3f4b")
        self.time_color = "#ffffff"
        self.unit_color = "#7fa6b5"
        self.btn_color = btn_color
        self.btn_text_color = "#06302a"
        self.progress = 1.0
        self.setFixedSize(170, 170)
        # 背景交给父级卡片自绘（卡片有竖向渐变），这里必须透明，否则会露出一块纯色矩形
        self.setStyleSheet("background: transparent;")

        # 悬停放大：鼠标落在圆环上时，圆环绕圆心轻轻放大一点点
        self._scale = 1.0
        self._hover_target = 1.0
        self._zoom = QVariantAnimation(self)
        self._zoom.setDuration(self.HOVER_DURATION)
        self._zoom.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._zoom.valueChanged.connect(self._on_zoom)
        self.setMouseTracking(True)
        self.installEventFilter(self)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 18, 0, 0)
        layout.setSpacing(2)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.label_time = EmbossLabel("00:00", gradient=True)
        self.label_time.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.label_time.setStyleSheet("background: transparent;")
        self.label_time.setFont(QFont(NUM_FONT, 22, QFont.Weight.Bold))
        self.label_time.set_emboss_colors("#ffffff", "#63c8dd",
                                          "rgba(0, 0, 0, 200)", "rgba(200, 245, 255, 95)",
                                          ring_color, "rgba(3, 26, 34, 242)")
        layout.addWidget(self.label_time)

        self.label_unit = TintLabel("min : sec")
        self.label_unit.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.label_unit.set_tint(self.unit_color, ring_color)
        self.label_unit.setFont(QFont(UI_FONT, 10))
        layout.addWidget(self.label_unit)

        self.btn = TintButton("开始计时")
        self.btn.setFixedSize(74, 24)
        self.btn.set_tint(btn_color, QColor(btn_color).lighter(112).name(),
                          self.btn_text_color, self.btn_text_color,
                          radius=12, font_size=10)
        layout.addWidget(self.btn, alignment=Qt.AlignmentFlag.AlignCenter)

        # 时间和按钮压在圆环上，鼠标划过它们时父控件收不到 Enter，
        # 所以给子控件也装上事件过滤器，悬停状态才不会跳
        for child in (self.label_time, self.label_unit, self.btn):
            child.setMouseTracking(True)
            child.installEventFilter(self)

    # -- 悬停放大 --------------------------------------------------

    HOVER_ZOOM = 1.08
    HOVER_DURATION = 190

    def _over_ring(self, pos) -> bool:
        if not self.rect().contains(pos):
            return False
        dx = pos.x() - self.width() / 2.0
        dy = pos.y() - self.height() / 2.0
        return math.hypot(dx, dy) <= RING_RADIUS + 10.0

    def _sync_hover(self) -> None:
        want = self.HOVER_ZOOM if self._over_ring(self.mapFromGlobal(QCursor.pos())) else 1.0
        if abs(want - self._hover_target) < 1e-4:
            return
        self._hover_target = want
        self._zoom.stop()
        self._zoom.setStartValue(self._scale)
        self._zoom.setEndValue(want)
        self._zoom.start()

    def _on_zoom(self, value) -> None:
        self._scale = float(value)
        self.update()

    def eventFilter(self, obj, event):
        t = event.type()
        if t in (QEvent.Type.Enter, QEvent.Type.Leave,
                 QEvent.Type.MouseMove, QEvent.Type.HoverMove):
            self._sync_hover()
        return super().eventFilter(obj, event)

    def mouseMoveEvent(self, event):
        self._sync_hover()
        super().mouseMoveEvent(event)

    def leaveEvent(self, event):
        self._sync_hover()
        super().leaveEvent(event)

    def apply_theme(self, ring_color, btn_color, card_bg, track, time_color,
                    unit_color, btn_text_color,
                    time_bottom=None, text_shadow="rgba(0, 0, 0, 165)",
                    text_highlight="rgba(255, 255, 255, 60)",
                    text_extrude=None, card_bottom=None) -> None:
        self.ring_color = parse_color(ring_color)
        self.btn_color = btn_color
        self.card_bg = parse_color(card_bg)
        self.card_bottom = parse_color(card_bottom) if card_bottom else self.card_bg
        self.track_color = parse_color(track)
        self.time_color = time_color
        self.unit_color = unit_color
        self.btn_text_color = btn_text_color

        # 背景交给父级卡片自绘（卡片有竖向渐变），这里必须透明，否则会露出一块纯色矩形
        self.setStyleSheet("background: transparent;")
        self.label_time.set_emboss_colors(
            self.time_color, time_bottom or self.time_color, text_shadow, text_highlight,
            ring_color, text_extrude)
        self.label_unit.set_tint(self.unit_color, ring_color)
        self.btn.set_tint(btn_color, QColor(btn_color).lighter(112).name(),
                          btn_text_color, btn_text_color, radius=12, font_size=10)
        self.update()

    def set_data(self, pct: float, time_str: str, btn_text: str) -> None:
        self.progress = max(0.0, min(1.0, pct))
        self.label_time.setText(time_str)
        self.btn.setText(btn_text)
        self.update()

    def _local_bg(self) -> QColor:
        """按自己在卡片里的纵向位置，插值出这一带的卡片底色。

        卡片本身画的是竖向渐变，环内遮罩必须用同一个颜色，否则会露出一块纯色圆斑。
        """
        parent = self.parentWidget()
        top = self.card_bg
        bottom = getattr(self, "card_bottom", self.card_bg)
        if parent is None or parent.height() <= 0:
            return QColor(top)
        center_y = float(self.y()) + self.height() / 2.0
        frac = max(0.0, min(1.0, center_y / float(parent.height())))
        return QColor(
            int(round(top.red() + (bottom.red() - top.red()) * frac)),
            int(round(top.green() + (bottom.green() - top.green()) * frac)),
            int(round(top.blue() + (bottom.blue() - top.blue()) * frac)),
        )

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        cx, cy = w / 2.0, h / 2.0
        radius = float(RING_RADIUS)

        # 悬停缩放：只缩放圆环本体，时间文本是子控件、不参与缩放，
        # 所以放大后字仍保持清晰，不会有位图拉伸的糊边
        if abs(self._scale - 1.0) > 1e-4:
            painter.translate(cx, cy)
            painter.scale(self._scale, self._scale)
            painter.translate(-cx, -cy)
        boost = 1.0 + 0.35 * max(0.0, self._scale - 1.0) / 0.06

        span = int(self.progress * 359.9 * 16)

        pen_bg = QPen(self.track_color, 5)
        pen_bg.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(pen_bg)
        painter.drawArc(cx - radius, cy - radius, radius * 2, radius * 2, 90 * 16, int(359.9 * 16))

        # 光晕只画在环带这一圈里（圆环减去内圆），环心保持完全透明，
        # 这样底下卡片自己的渐变能原样透出来，不会出现纯色圆斑
        ring_band = QPainterPath()
        ring_band.addEllipse(QPointF(cx, cy), radius + 8.0, radius + 8.0)
        hole = QPainterPath()
        hole.addEllipse(QPointF(cx, cy), radius - 7.0, radius - 7.0)
        ring_band = ring_band.subtracted(hole)

        painter.save()
        painter.setClipPath(ring_band)
        # 由外向内逐层加宽加深，最外一层只有 alpha 9，边缘不会出现硬色阶
        for width, alpha in ((14, 9), (11, 18), (8, 34), (6, 54), (5, 82)):
            glow = QColor(self.ring_color)
            glow.setAlpha(min(255, int(round(alpha * boost))))
            pen = QPen(glow, width)
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            painter.setPen(pen)
            painter.drawArc(cx - radius, cy - radius, radius * 2, radius * 2, 90 * 16, span)
        painter.restore()

        pen_main = QPen(self.ring_color, 5)
        pen_main.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(pen_main)
        painter.drawArc(cx - radius, cy - radius, radius * 2, radius * 2, 90 * 16, span)


def parse_color(value) -> QColor:
    """把主题里的颜色字符串转成 QColor。

    QColor 本身不认 CSS 的 rgba(...) 写法，直接传会得到无效颜色（渲染成纯黑），
    这里手动解析，避免高光/阴影全部变黑。
    """
    if isinstance(value, QColor):
        return QColor(value)
    s = str(value).strip()
    low = s.lower()
    if low.startswith(("rgba(", "rgb(")):
        inner = s[s.find("(") + 1:s.rfind(")")]
        parts = [p.strip() for p in inner.split(",") if p.strip()]
        try:
            r, g, b = (int(round(float(parts[0]))), int(round(float(parts[1]))),
                       int(round(float(parts[2]))))
        except (ValueError, IndexError):
            return QColor(s)
        alpha = 255
        if len(parts) > 3:
            raw = parts[3]
            if raw.endswith("%"):
                alpha = int(round(float(raw[:-1]) * 2.55))
            else:
                a = float(raw)
                alpha = int(round(a * 255)) if a <= 1.0 else int(round(a))
        return QColor(max(0, min(255, r)), max(0, min(255, g)),
                      max(0, min(255, b)), max(0, min(255, alpha)))
    return QColor(s)


def mix_color(a: QColor, b: QColor, k: float) -> QColor:
    """在两个颜色之间线性插值（含 alpha），k 超出 0~1 会被夹住。"""
    k = max(0.0, min(1.0, float(k)))
    return QColor(
        int(round(a.red() + (b.red() - a.red()) * k)),
        int(round(a.green() + (b.green() - a.green()) * k)),
        int(round(a.blue() + (b.blue() - a.blue()) * k)),
        int(round(a.alpha() + (b.alpha() - a.alpha()) * k)),
    )


def css_rgba(c: QColor) -> str:
    """QColor 转 QSS 可用的 rgba() 字符串。"""
    return f"rgba({c.red()}, {c.green()}, {c.blue()}, {c.alpha()})"


# 原生标题栏（Windows 11 DWM 属性）
_DWMWA_USE_IMMERSIVE_DARK_MODE = 20
_DWMWA_USE_IMMERSIVE_DARK_MODE_OLD = 19
_DWMWA_BORDER_COLOR = 34
_DWMWA_CAPTION_COLOR = 35
_DWMWA_TEXT_COLOR = 36


def apply_native_titlebar(window, dark: bool, caption: str, text: str,
                          border: str = None) -> bool:
    """把 Windows 原生标题栏（含最小化/最大化/关闭）染成主题色。

    Win11 才支持 CAPTION_COLOR / TEXT_COLOR；老系统上调用会失败，
    这里只静默放弃，退回系统默认外观，不影响程序运行。
    """
    if sys.platform != "win32":
        return False
    try:
        import ctypes
        from ctypes import wintypes

        dwm = ctypes.WinDLL("dwmapi")
        hwnd = wintypes.HWND(int(window.winId()))

        flag = ctypes.c_int(1 if dark else 0)
        if dwm.DwmSetWindowAttribute(hwnd, _DWMWA_USE_IMMERSIVE_DARK_MODE,
                                     ctypes.byref(flag), ctypes.sizeof(flag)) != 0:
            dwm.DwmSetWindowAttribute(hwnd, _DWMWA_USE_IMMERSIVE_DARK_MODE_OLD,
                                      ctypes.byref(flag), ctypes.sizeof(flag))

        # DWM 要的是 COLORREF：0x00BBGGRR
        def colorref(value):
            c = parse_color(value)
            return wintypes.DWORD(c.red() | (c.green() << 8) | (c.blue() << 16))

        applied = False
        for attr, value in ((_DWMWA_CAPTION_COLOR, caption),
                            (_DWMWA_TEXT_COLOR, text),
                            (_DWMWA_BORDER_COLOR, border or caption)):
            if not value:
                continue
            ref = colorref(value)
            hr = dwm.DwmSetWindowAttribute(hwnd, attr, ctypes.byref(ref),
                                           ctypes.sizeof(ref))
            applied = applied or (hr == 0)
        return applied
    except Exception:
        return False


class CrystalCard(QWidget):
    """带立体边框的玻璃卡片。

    面板由 paintEvent 自绘：实体底色 + 顶部内反光带 + 底部内阴影带 +
    上亮下暗的外框 + 上暗下亮的 1px 内框，形成类似玻璃块被顶起的效果。
    几何尺寸与 QSS 方案一致，布局不受影响。
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self.radius = 18.0
        self._bg = QColor("#0f2a33")
        self._bg_bottom = None
        self._rim_top = QColor(190, 240, 255, 78)
        self._rim_bottom = QColor(0, 0, 0, 90)
        self._inner_top = QColor(0, 0, 0, 55)
        self._inner_bottom = QColor(255, 255, 255, 40)
        self._gloss = 26
        self._shade = 34
        self._shade_color = QColor(0, 0, 0, 255)

    def set_panel_colors(self, bg, bottom=None, rim_top=None, rim_bottom=None,
                         inner_top=None, inner_bottom=None, gloss=26, shade=34,
                         shade_color=None) -> None:
        self._bg = parse_color(bg)
        self._bg_bottom = parse_color(bottom) if bottom else None
        if rim_top is not None:
            self._rim_top = parse_color(rim_top)
        if rim_bottom is not None:
            self._rim_bottom = parse_color(rim_bottom)
        if inner_top is not None:
            self._inner_top = parse_color(inner_top)
        if inner_bottom is not None:
            self._inner_bottom = parse_color(inner_bottom)
        self._gloss = gloss
        self._shade = shade
        if shade_color is not None:
            self._shade_color = parse_color(shade_color)
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        rect = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        path = QPainterPath()
        path.addRoundedRect(rect, self.radius, self.radius)

        # 面板底色
        if self._bg_bottom is None:
            painter.fillPath(path, self._bg)
        else:
            body = QLinearGradient(0.0, rect.top(), 0.0, rect.bottom())
            body.setColorAt(0.0, self._bg)
            body.setColorAt(1.0, self._bg_bottom)
            painter.fillPath(path, QBrush(body))

        painter.save()
        painter.setClipPath(path)

        # 顶部内反光：让上沿看起来是受光面（带高随卡片尺寸放大）
        band = max(14.0, min(30.0, rect.height() * 0.12))
        gloss = QLinearGradient(0.0, rect.top(), 0.0, rect.top() + band)
        gloss.setColorAt(0.0, QColor(255, 255, 255, min(255, self._gloss)))
        gloss.setColorAt(0.42, QColor(255, 255, 255, int(self._gloss * 0.4)))
        gloss.setColorAt(1.0, QColor(255, 255, 255, 0))
        painter.fillRect(QRectF(rect.left(), rect.top(), rect.width(), band), QBrush(gloss))

        # 紧贴上沿的一道镜面高光：玻璃棱角最亮的一条
        if self._gloss > 0:
            painter.fillRect(QRectF(rect.left() + 1.0, rect.top() + 0.6,
                                    rect.width() - 2.0, 1.6),
                             QColor(255, 255, 255, min(255, int(self._gloss * 2.6))))

        # 底部内阴影：压暗下沿，和上沿形成起伏
        shade_band = band * 0.8
        shade_color = QColor(self._shade_color)
        shade_color.setAlpha(min(255, self._shade))
        shade = QLinearGradient(0.0, rect.bottom() - shade_band, 0.0, rect.bottom())
        shade.setColorAt(0.0, QColor(shade_color.red(), shade_color.green(),
                                    shade_color.blue(), 0))
        shade.setColorAt(0.55, QColor(shade_color.red(), shade_color.green(),
                                     shade_color.blue(), int(shade_color.alpha() * 0.45)))
        shade.setColorAt(1.0, shade_color)
        painter.fillRect(QRectF(rect.left(), rect.bottom() - shade_band,
                                rect.width(), shade_band), QBrush(shade))

        painter.restore()

        # 外框：上亮下暗，像玻璃的受光棱边
        rim = QLinearGradient(0.0, rect.top(), 0.0, rect.bottom())
        rim.setColorAt(0.0, self._rim_top)
        fade = QColor(self._rim_top)
        fade.setAlpha(int(self._rim_top.alpha() * 0.35))
        rim.setColorAt(0.55, fade)
        rim.setColorAt(1.0, self._rim_bottom)
        pen = QPen(QBrush(rim), 1.0)
        painter.strokePath(path, pen)

        # 内框：上暗下亮，反向一道细线，做出被压出来的斜面
        # 两端都透明时直接跳过，否则全透明渐变会被 Qt 当成无效笔刷画成黑线
        if self._inner_top.alpha() > 0 or self._inner_bottom.alpha() > 0:
            inner_rect = rect.adjusted(1.0, 1.0, -1.0, -1.0)
            inner_path = QPainterPath()
            inner_path.addRoundedRect(inner_rect, self.radius - 1.0, self.radius - 1.0)

            inner = QLinearGradient(0.0, inner_rect.top(), 0.0, inner_rect.bottom())
            inner.setColorAt(0.0, self._inner_top)
            top_fade = QColor(self._inner_top)
            top_fade.setAlpha(0)
            inner.setColorAt(0.45, top_fade)
            bottom_fade = QColor(self._inner_bottom)
            bottom_fade.setAlpha(0)
            inner.setColorAt(0.55, bottom_fade)
            inner.setColorAt(1.0, self._inner_bottom)

            painter.strokePath(inner_path, QPen(QBrush(inner), 1.0))


def add_soft_shadow(widget, blur=14, offset_y=3, alpha=90) -> QGraphicsDropShadowEffect:
    shadow = QGraphicsDropShadowEffect()
    shadow.setColor(QColor(0, 0, 0, alpha))
    shadow.setBlurRadius(blur)
    shadow.setOffset(0, offset_y)
    widget.setGraphicsEffect(shadow)
    return shadow


def tune_soft_shadow(shadow, blur, offset_y, alpha, color="#000000") -> None:
    if shadow is None:
        return
    c = QColor(color)
    c.setAlpha(alpha)
    shadow.setColor(c)
    shadow.setBlurRadius(blur)
    shadow.setOffset(0, offset_y)


class TimerCard(CrystalCard):
    """一个独立的倒计时卡片。

    计时内核使用 QTimer + 单调时钟，避免 QThread.sleep 累积漂移；
    支持开始 / 暂停 / 继续 / 重置。
    """

    timeup = Signal(object)

    IDLE, RUNNING, PAUSED = range(3)

    def __init__(self, key, title, ring_color, btn_color, default_min):
        super().__init__()
        self.key = key
        self.title_text = title
        self.total_sec = int(default_min) * 60
        self.remain_ms = self.total_sec * 1000
        self.deadline = 0.0
        self.state = self.IDLE
        self.theme = THEMES["dark"]

        self._timer = QTimer(self)
        self._timer.setInterval(200)
        self._timer.timeout.connect(self._on_tick)

        self.setObjectName("TimerCard")
        # 背景由 CrystalCard.paintEvent 自绘，这里只保留 1px 透明边框占位，
        # 保证内容区尺寸与之前的 QSS 方案完全一致
        self.setStyleSheet("""
        QWidget#TimerCard {
            background: transparent;
            border: 1px solid transparent;
            border-radius: 18px;
        }
        """)
        self._shadow_fx = add_soft_shadow(self)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 12, 16, 14)
        layout.setSpacing(4)

        title_row = QHBoxLayout()
        title_row.setContentsMargins(0, 0, 0, 0)
        self.label_title = EmbossLabel(title)
        self.label_title.setFont(QFont(UI_FONT, 12, QFont.Weight.Bold))
        self.label_title.setStyleSheet("background: transparent;")
        self.label_title.set_emboss_colors("#ecf9ff", "#ecf9ff",
                                           "rgba(0, 0, 0, 200)", "rgba(200, 245, 255, 95)",
                                           None, "rgba(3, 26, 34, 242)")
        title_row.addWidget(self.label_title)
        title_row.addStretch()

        self.btn_reset = TintButton("↺")
        self.btn_reset.setFixedSize(20, 20)
        self.btn_reset.setToolTip("重置本轮计时")
        self.btn_reset.set_tint("rgba(0, 0, 0, 0)", "rgba(140, 215, 235, 38)",
                                "#7fa6b5", "#ecf9ff", radius=10, font_size=13)
        self.btn_reset.clicked.connect(self.reset)
        title_row.addWidget(self.btn_reset)
        layout.addLayout(title_row)

        self.ring = RingWidget(ring_color, btn_color)
        self.ring.btn.clicked.connect(self.toggle)
        layout.addStretch()
        layout.addWidget(self.ring, alignment=Qt.AlignmentFlag.AlignCenter)
        layout.addStretch()
        self.update_display()

    # -- 状态 ----------------------------------------------------

    @property
    def running(self) -> bool:
        return self.state == self.RUNNING

    def _remaining_sec(self) -> int:
        if self.state == self.RUNNING:
            return max(0, math.ceil(self.deadline - time.monotonic()))
        return max(0, math.ceil(self.remain_ms / 1000))

    def update_display(self) -> None:
        remain = self._remaining_sec()
        time_str = f"{remain // 60:02d}:{remain % 60:02d}"
        pct = remain / self.total_sec if self.total_sec else 0.0
        if self.state == self.RUNNING:
            btn_text = "暂停"
        elif self.state == self.PAUSED:
            btn_text = "继续"
        else:
            btn_text = "开始计时"
        self.ring.set_data(pct, time_str, btn_text)

    # -- 计时 ----------------------------------------------------

    def start(self, minutes=None) -> None:
        if minutes is not None:
            self.total_sec = max(1, int(minutes)) * 60
            self.remain_ms = self.total_sec * 1000
        if self.state == self.IDLE:
            self.remain_ms = self.total_sec * 1000
        self.deadline = time.monotonic() + self.remain_ms / 1000.0
        self.state = self.RUNNING
        self._timer.start()
        self.update_display()

    def pause(self) -> None:
        if self.state != self.RUNNING:
            return
        self.remain_ms = max(0, int((self.deadline - time.monotonic()) * 1000))
        self._timer.stop()
        self.state = self.PAUSED
        self.update_display()

    def reset(self) -> None:
        self._timer.stop()
        self.state = self.IDLE
        self.remain_ms = self.total_sec * 1000
        self.update_display()

    def toggle(self) -> None:
        if self.state == self.RUNNING:
            self.pause()
        elif self.state == self.PAUSED:
            self.start()
        else:
            parent = self.window()
            dlg = QInputDialog(parent)
            dlg.setInputMode(QInputDialog.InputMode.IntInput)
            dlg.setLabelText("设置时长（分钟）")
            dlg.setIntValue(self.total_sec // 60)
            dlg.setIntMinimum(1)
            dlg.setIntMaximum(999)
            dlg.setWindowTitle(self.title_text)
            dlg.setStyleSheet(self._dialog_qss())
            if dlg.exec() == QDialog.DialogCode.Accepted:
                self.start(dlg.intValue())
            else:
                self.update_display()
            if self.total_sec:
                QSettings(ORG_NAME, APP_NAME).setValue(f"{self.key}_min", self.total_sec // 60)

    def _on_tick(self) -> None:
        if self.state != self.RUNNING:
            return
        remain = self.deadline - time.monotonic()
        if remain <= 0:
            self._timer.stop()
            self.state = self.IDLE
            self.remain_ms = self.total_sec * 1000
            self.update_display()
            self.timeup.emit(self)
            return
        self.update_display()

    def _dialog_qss(self) -> str:
        t = self.theme
        return f"""
        QInputDialog {{ background-color: {t['dialog_bg']}; }}
        QLabel {{ color: {t['dialog_text']}; font-size:12px; }}
        QSpinBox {{
            background-color: {t['input_bg']};
            color: {t['dialog_text']};
            border: 1px solid {t['input_border']};
            border-radius: 6px;
            padding: 4px;
        }}
        QPushButton {{
            background-color: {t['dialog_ok']};
            color: {t['dialog_ok_text']};
            border-radius: 8px;
            padding: 6px 14px;
            border: none;
        }}
        """

    # -- 主题 ----------------------------------------------------

    def apply_theme(self, theme, card_bg, ring_color, btn_color, btn_text_color) -> None:
        self.theme = theme
        # 计时卡必须保持纯色底：环内光晕的遮罩靠它挡住，换渐变会露边
        self.set_panel_colors(card_bg, QColor(card_bg).darker(112).name(),
                              rim_top=theme['panel_rim_top'],
                              rim_bottom=theme['panel_rim_bottom'],
                              inner_top=theme['panel_inner_top'],
                              inner_bottom=theme['panel_inner_bottom'],
                              gloss=theme['panel_gloss'],
                              shade=theme['panel_shade'],
                              shade_color=theme['panel_shade_color'])
        self._card_bottom = QColor(card_bg).darker(112).name()
        if theme is THEMES["dark"]:
            tune_soft_shadow(getattr(self, "_shadow_fx", None), 22, 5, 135, "#000000")
        else:
            tune_soft_shadow(getattr(self, "_shadow_fx", None), 28, 7, 62, "#4f94ac")
        self.label_title.set_emboss_colors(theme['card_title'], theme['card_title'],
                                           theme['text_shadow'], theme['text_highlight'])
        hover_wash = parse_color(theme['panel_rim_top'])
        hover_wash.setAlpha(40)
        self.btn_reset.set_tint("rgba(0, 0, 0, 0)", css_rgba(hover_wash),
                                theme['unit'], theme['card_title'],
                                radius=10, font_size=13)
        self.ring.apply_theme(ring_color, btn_color, card_bg,
                              theme["track"], theme["time"], theme["unit"], btn_text_color,
                              theme.get("time_bottom"), theme.get("text_shadow", "rgba(0, 0, 0, 165)"),
                              theme.get("text_highlight", "rgba(255, 255, 255, 60)"),
                              theme.get("text_extrude"),
                              card_bottom=QColor(card_bg).darker(112).name())
        self.update_display()


class NoteDialog(QDialog):
    """编辑事项卡内容。"""

    def __init__(self, text: str, theme, parent=None):
        super().__init__(parent)
        self.setWindowTitle("编辑事项提醒")
        self.resize(360, 220)
        self._theme = theme
        self._dark = QColor(theme.get("dialog_bg", "#0f2733")).lightness() < 110
        self.setStyleSheet(f"""
        QDialog {{ background-color: {theme['dialog_bg']}; }}
        QLabel {{ color: {theme['dialog_text']}; font-size:12px; }}
        QTextEdit {{
            background-color: {theme['input_bg']};
            color: {theme['dialog_text']};
            border: 1px solid {theme['input_border']};
            border-radius: 8px;
            padding: 6px;
        }}
        QPushButton {{
            background-color: {theme['dialog_ok']};
            color: {theme['dialog_ok_text']};
            border-radius: 8px;
            padding: 6px 14px;
            border: none;
        }}
        QPushButton#ghost {{
            background-color: transparent;
            color: {theme['dialog_text']};
            border: 1px solid {theme['input_border']};
        }}
        """)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 14, 16, 14)
        lay.setSpacing(10)

        self.edit = QTextEdit()
        self.edit.setPlainText(text)
        self.edit.setFont(QFont(UI_FONT, 10))
        lay.addWidget(self.edit)

        row = QHBoxLayout()
        btn_default = QPushButton("恢复默认")
        btn_default.setObjectName("ghost")
        btn_default.clicked.connect(lambda: self.edit.setPlainText(DEFAULT_NOTE))
        btn_ok = QPushButton("保存")
        btn_ok.clicked.connect(self.accept)
        row.addWidget(btn_default)
        row.addStretch()
        row.addWidget(btn_ok)
        lay.addLayout(row)

    def value(self) -> str:
        return self.edit.toPlainText().strip()

    def showEvent(self, event):
        super().showEvent(event)
        t = self._theme
        apply_native_titlebar(self, self._dark,
                              t.get("titlebar_bg"), t.get("titlebar_text"),
                              t.get("titlebar_border"))


# ---------------------------------------------------------------- 主窗口

class MainWindow(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(APP_TITLE)
        self.resize(620, 452)
        self.setMinimumSize(580, 434)

        self.settings = QSettings(ORG_NAME, APP_NAME)
        self._really_quit = False

        icon_path = resource_path("assets/app.ico")
        self._icon = QIcon(icon_path) if Path(icon_path).exists() else QIcon()
        if not self._icon.isNull():
            self.setWindowIcon(self._icon)

        self.setObjectName("Root")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)

        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(22, 18, 22, 22)
        main_layout.setSpacing(14)

        # 顶部标题栏
        title_row = QHBoxLayout()
        self.title_label = EmbossLabel(APP_TITLE)
        self.title_label.setFont(QFont(TITLE_FONT or UI_FONT, 17, QFont.Weight.Bold))
        self.title_label.setStyleSheet("background: transparent;")
        self.title_label.set_emboss_colors("#ecf9ff", "#cfeaf3",
                                           "rgba(0, 0, 0, 200)", "rgba(210, 248, 255, 120)",
                                           None, "rgba(3, 26, 34, 242)")

        self.switch_label = TintLabel("dark mode")
        self.switch_label.setFont(QFont(UI_FONT, 10))
        self.switch_label.set_tint("#7fa6b5", "#ecf9ff")

        self.switch = ToggleSwitch(True)
        self.switch.toggled.connect(self.on_switch_toggled)

        title_row.addWidget(self.title_label)
        title_row.addStretch()
        title_row.addWidget(self.switch_label)
        title_row.addSpacing(6)
        title_row.addWidget(self.switch)
        main_layout.addLayout(title_row)

        # 事项提醒卡片
        self.note_card = CrystalCard()
        self.note_card.setObjectName("NoteCard")
        self.note_card.setStyleSheet("""
        QWidget#NoteCard {
            background: transparent;
            border: 1px solid transparent;
            border-radius: 18px;
        }
        """)
        self._note_shadow_fx = add_soft_shadow(self.note_card)

        note_lay = QVBoxLayout(self.note_card)
        note_lay.setContentsMargins(18, 12, 18, 14)
        note_lay.setSpacing(6)

        note_head = QHBoxLayout()
        note_head.setContentsMargins(0, 0, 0, 0)
        self.note_title = EmbossLabel("事项提醒")
        self.note_title.setFont(QFont(UI_FONT, 14, QFont.Weight.Bold))
        self.note_title.setStyleSheet("background: transparent;")
        self.note_title.set_emboss_colors("#ecf9ff", "#cfeaf3",
                                          "rgba(0, 0, 0, 200)", "rgba(210, 248, 255, 110)",
                                          None, "rgba(3, 26, 34, 242)")
        note_head.addWidget(self.note_title)
        note_head.addStretch()

        self.btn_edit_note = TintButton("编辑")
        self.btn_edit_note.setFixedSize(44, 20)
        self.btn_edit_note.set_tint("rgba(0, 0, 0, 0)", "rgba(140, 215, 235, 38)",
                                    "#7fa6b5", "#7cf0d5", radius=6, font_size=11)
        self.btn_edit_note.clicked.connect(self.edit_note)
        note_head.addWidget(self.btn_edit_note)
        note_lay.addLayout(note_head)

        self.note_content = TintLabel(self.settings.value("note_text", DEFAULT_NOTE))
        self.note_content.setFont(QFont(UI_FONT, 10))
        self.note_content.set_tint("#a8c5d2", "#ecf9ff")
        self.note_content.setAlignment(Qt.AlignmentFlag.AlignLeft)
        self.note_content.setWordWrap(True)
        note_lay.addWidget(self.note_content)
        main_layout.addWidget(self.note_card)

        # 双定时器并排
        timer_row = QHBoxLayout()
        timer_row.setSpacing(14)

        self.win_hwnd = int(self.winId()) if FLASH_SUPPORT else 0

        eye_min = int(self.settings.value("eye_min", 20))
        water_min = int(self.settings.value("water_min", 60))

        self.card_eye = TimerCard("eye", "护眼定时器", "#86efac", "#22c55e", eye_min)
        self.card_water = TimerCard("water", "喝水定时器", "#93c5fd", "#3b82f6", water_min)
        self.card_eye.timeup.connect(self.on_timeup)
        self.card_water.timeup.connect(self.on_timeup)

        timer_row.addWidget(self.card_eye)
        timer_row.addWidget(self.card_water)
        main_layout.addLayout(timer_row, stretch=1)

        # 托盘
        self.tray = None
        if QSystemTrayIcon.isSystemTrayAvailable():
            self.tray = QSystemTrayIcon(self._icon, self)
            self.tray.setToolTip(APP_TITLE)
            menu = QMenu(self)
            act_show = menu.addAction("显示主窗口")
            act_show.triggered.connect(self.show_main)
            menu.addSeparator()
            act_eye = menu.addAction("开始 / 暂停 护眼")
            act_eye.triggered.connect(self.card_eye.toggle)
            act_water = menu.addAction("开始 / 暂停 喝水")
            act_water.triggered.connect(self.card_water.toggle)
            menu.addSeparator()
            act_quit = menu.addAction("退出")
            act_quit.triggered.connect(self.quit_app)
            self.tray.setContextMenu(menu)
            self.tray.activated.connect(self._on_tray_activated)
            self.tray.show()

        self.apply_theme(self.settings.value("theme", "dark"))

    # -- 交互 ----------------------------------------------------

    def edit_note(self) -> None:
        theme = THEMES[self.settings.value("theme", "dark")]
        dlg = NoteDialog(self.note_content.text(), theme, self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            text = dlg.value() or DEFAULT_NOTE
            self.note_content.setText(text)
            self.settings.setValue("note_text", text)

    def on_switch_toggled(self, checked: bool) -> None:
        mode = "dark" if checked else "light"
        self.settings.setValue("theme", mode)
        self.apply_theme(mode)

    def apply_theme(self, mode: str) -> None:
        mode = mode if mode in THEMES else "dark"
        t = THEMES[mode]

        self.setStyleSheet(f"""
        QWidget#Root {{
            background: qradialgradient(cx:0.22, cy:0.0, radius:1.35, fx:0.22, fy:0.0,
                stop:0 {t['window_top']}, stop:0.45 {t['window']}, stop:1 {t['window_bottom']});
        }}
        """)

        palette = self.palette()
        palette.setColor(QPalette.ColorRole.Window, QColor(t["window"]))
        self.setPalette(palette)
        self.setAutoFillBackground(True)
        self.switch_label.setText("dark mode" if mode == "dark" else "light mode")

        self.title_label.set_emboss_colors(t['title'], QColor(t['title']).darker(132).name(),
                                           t['text_shadow'], t['text_highlight'],
                                           None, t['text_extrude'], t.get('text_soft', 3),
                                           t.get('text_gloss', 46))
        self.switch_label.set_tint(t['switch_label'], t['card_title'])

        self.note_card.set_panel_colors(t['note_card_top'], t['note_card_bottom'],
                                        rim_top=t['panel_rim_top'],
                                        rim_bottom=t['panel_rim_bottom'],
                                        inner_top=t['panel_inner_top'],
                                        inner_bottom=t['panel_inner_bottom'],
                                        gloss=t['panel_gloss'],
                                        shade=t['panel_shade'],
                                        shade_color=t['panel_shade_color'])
        if mode == "dark":
            tune_soft_shadow(getattr(self, "_note_shadow_fx", None), 22, 5, 135, "#000000")
        else:
            tune_soft_shadow(getattr(self, "_note_shadow_fx", None), 28, 7, 62, "#4f94ac")
        self.note_title.set_emboss_colors(t['note_title'], QColor(t['note_title']).darker(126).name(),
                                          t['text_shadow'], t['text_highlight'],
                                          None, t['text_extrude'], t.get('text_soft', 3),
                                           t.get('text_gloss', 46))
        self.note_content.set_tint(
            t['note_text'], mix_color(parse_color(t['note_text']),
                                      parse_color(t['note_title']), 0.45).name())
        wash = parse_color(t['eye_ring'])
        wash.setAlpha(40)
        self.btn_edit_note.set_tint("rgba(0, 0, 0, 0)", css_rgba(wash),
                                    t['unit'], t['eye_ring'], radius=6, font_size=11)

        self.card_eye.apply_theme(t, t["eye_card"], t["eye_ring"], t["eye_btn"], t["eye_btn_text"])
        self.card_water.apply_theme(t, t["water_card"], t["water_ring"],
                                    t["water_btn"], t["water_btn_text"])
        self.switch.set_colors(t["switch_on"], t["switch_off"], t["switch_knob"])
        self.switch.setChecked(mode == "dark")

        # 标题栏跟着主题走（应用壳才看得到，截图里拍不到）
        self._theme_mode = mode
        self._sync_titlebar()

    def _sync_titlebar(self) -> None:
        mode = getattr(self, "_theme_mode", "dark")
        t = THEMES[mode]
        apply_native_titlebar(self, mode == "dark",
                              t.get("titlebar_bg"), t.get("titlebar_text"),
                              t.get("titlebar_border"))

    def showEvent(self, event):
        super().showEvent(event)
        # 主题在 show 之前设过一遍，但控件 polish 之后渐变底不一定会重新应用，
        # 这里按当前主题再套一次，保证首帧底色就是对的（幂等，不会重启动画）
        if not getattr(self, "_theme_after_show", False):
            self._theme_after_show = True
            self.apply_theme(getattr(self, "_theme_mode", "dark"))
        # 窗口真正显示后 DWM 才会认标题栏属性，这里再刷一次
        self._sync_titlebar()

    def on_timeup(self, card: TimerCard) -> None:
        flash_window(self.win_hwnd)
        if self.tray and self.tray.isVisible():
            self.tray.showMessage(
                f"{card.title_text}时间到", "站起来活动一下，看看 6 米外的东西。",
                QSystemTrayIcon.MessageIcon.Information, 6000,
            )

        t = THEMES[self.settings.value("theme", "dark")]
        dlg = QDialog(self)
        dlg.setWindowTitle("提醒")
        dlg.setModal(True)
        dlg.resize(260, 130)
        dlg.setStyleSheet(f"""
        QDialog {{ background-color: {t['dialog_bg']}; }}
        QLabel {{ color: {t['dialog_text']}; font-size:13px; }}
        QPushButton {{
            background-color: {t['dialog_ok']};
            color: {t['dialog_ok_text']};
            border-radius: 8px;
            padding: 6px 16px;
            border: none;
        }}
        QPushButton#ghost {{
            background-color: transparent;
            color: {t['dialog_text']};
            border: 1px solid {t['input_border']};
        }}
        """)
        lay = QVBoxLayout(dlg)
        lay.setContentsMargins(24, 20, 24, 20)
        lay.setSpacing(14)
        msg = QLabel(f"{card.title_text} 时间到！")
        msg.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(msg)

        row = QHBoxLayout()
        btn_next = QPushButton("开始下一轮")
        btn_next.clicked.connect(dlg.accept)
        btn_stop = QPushButton("停止")
        btn_stop.setObjectName("ghost")
        btn_stop.clicked.connect(dlg.reject)
        row.addWidget(btn_next)
        row.addWidget(btn_stop)
        lay.addLayout(row)

        apply_native_titlebar(dlg, QColor(t["dialog_bg"]).lightness() < 110,
                              t.get("titlebar_bg"), t.get("titlebar_text"),
                              t.get("titlebar_border"))
        dlg.raise_()
        dlg.activateWindow()
        if dlg.exec() == QDialog.DialogCode.Accepted:
            card.start()
        else:
            card.reset()

    def show_main(self) -> None:
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def _on_tray_activated(self, reason) -> None:
        if reason in (QSystemTrayIcon.ActivationReason.Trigger,
                      QSystemTrayIcon.ActivationReason.DoubleClick):
            self.show_main()

    def quit_app(self) -> None:
        self._really_quit = True
        self.card_eye.reset()
        self.card_water.reset()
        if self.tray:
            self.tray.hide()
        QApplication.quit()

    def closeEvent(self, event) -> None:
        # 关闭窗口即退出程序，不驻留托盘
        self.settings.setValue("eye_min", self.card_eye.total_sec // 60)
        self.settings.setValue("water_min", self.card_water.total_sec // 60)
        self._really_quit = True
        self.card_eye.reset()
        self.card_water.reset()
        if self.tray:
            self.tray.hide()
        event.accept()
        QApplication.quit()


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setOrganizationName(ORG_NAME)
    app.setApplicationDisplayName(APP_TITLE)
    app.setApplicationVersion(VERSION)
    app.setQuitOnLastWindowClosed(True)

    icon_path = resource_path("assets/app.ico")
    if Path(icon_path).exists():
        app.setWindowIcon(QIcon(icon_path))

    win = MainWindow()
    win.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
