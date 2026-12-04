# -*- coding: utf-8 -*-
"""渲染主界面截图，用于 README / Release 说明。

默认使用真实窗口渲染（中文字体正常）；设置 EYE_SHOT_OFFSCREEN=1 可离屏运行，
但离屏平台通常缺少中文字体，汉字会显示为方框。

运行：
    python tools/shot.py dark
    python tools/shot.py light
"""

import os
import sys
import time
from pathlib import Path

if os.environ.get("EYE_SHOT_OFFSCREEN") == "1":
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from PySide6.QtCore import QSettings  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

import eye_reminder as er  # noqa: E402


def pump(app, rounds=30, delay=0.02):
    for _ in range(rounds):
        app.processEvents()
        time.sleep(delay)


def main() -> int:
    mode = sys.argv[1] if len(sys.argv) > 1 else "dark"
    if mode not in er.THEMES:
        mode = "dark"

    app = QApplication(sys.argv)
    app.setApplicationName(er.APP_NAME)
    app.setOrganizationName(er.ORG_NAME)

    # 独立设置路径，避免污染真实用户配置
    QSettings.setDefaultFormat(QSettings.Format.IniFormat)
    QSettings.setPath(QSettings.Format.IniFormat, QSettings.Scope.UserScope,
                      str(ROOT / "docs" / ".qsettings"))

    win = er.MainWindow()
    win.show()
    pump(app)
    win.apply_theme(mode)
    pump(app)

    # 给个中间态，截图更有说明性
    win.card_eye.total_sec = 20 * 60
    win.card_eye.remain_ms = (14 * 60 + 32) * 1000
    win.card_eye.state = er.TimerCard.PAUSED
    win.card_eye.update_display()

    win.card_water.total_sec = 60 * 60
    win.card_water.remain_ms = (41 * 60 + 8) * 1000
    win.card_water.state = er.TimerCard.PAUSED
    win.card_water.update_display()

    pump(app, rounds=40)

    out = ROOT / "docs" / f"screenshot-{mode}.png"
    out.parent.mkdir(parents=True, exist_ok=True)
    pm = win.grab()
    pm.save(str(out), "PNG")
    print(f"saved -> {out} ({pm.width()}x{pm.height()})")

    win.card_eye.reset()
    win.card_water.reset()
    win.hide()
    pump(app, rounds=5)
    return 0


if __name__ == "__main__":
    sys.exit(main())
