# -*- coding: utf-8 -*-
"""用指定字体渲染一张主界面预览，比较换字体的观感。

运行：
    python tools/font_preview.py <字体文件路径> <dark|light> <输出文件名>
"""

import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from PySide6.QtCore import QSettings  # noqa: E402
from PySide6.QtGui import QFontDatabase  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402


def pump(app, rounds=30, delay=0.02):
    for _ in range(rounds):
        app.processEvents()
        time.sleep(delay)


def main() -> int:
    font_path = sys.argv[1]
    mode = sys.argv[2] if len(sys.argv) > 2 else "dark"
    out_name = sys.argv[3] if len(sys.argv) > 3 else "preview"

    app = QApplication(sys.argv)

    font_id = QFontDatabase.addApplicationFont(font_path)
    if font_id < 0:
        print(f"font load failed: {font_path}")
        return 1
    family = QFontDatabase.applicationFontFamilies(font_id)[0]
    print(f"font family = {family}")

    # 必须在导入主程序之前注入，模块级常量才会读到这里
    if len(sys.argv) > 4 and sys.argv[4] == "title":
        os.environ["EYE_TITLE_FONT"] = family
    else:
        os.environ["EYE_UI_FONT"] = family
        os.environ["EYE_NUM_FONT"] = family
    import eye_reminder as er  # noqa: E402

    app.setApplicationName(er.APP_NAME)
    app.setOrganizationName(er.ORG_NAME)
    QSettings.setDefaultFormat(QSettings.Format.IniFormat)
    QSettings.setPath(QSettings.Format.IniFormat, QSettings.Scope.UserScope,
                      str(ROOT / "docs" / ".qsettings"))

    win = er.MainWindow()
    win.show()
    pump(app)
    win.apply_theme(mode)
    pump(app)

    win.card_eye.total_sec = 20 * 60
    win.card_eye.remain_ms = (14 * 60 + 32) * 1000
    win.card_eye.state = er.TimerCard.PAUSED
    win.card_eye.update_display()

    win.card_water.total_sec = 60 * 60
    win.card_water.remain_ms = (41 * 60 + 8) * 1000
    win.card_water.state = er.TimerCard.PAUSED
    win.card_water.update_display()

    pump(app, rounds=40)

    out = ROOT / "docs" / f"{out_name}.png"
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
