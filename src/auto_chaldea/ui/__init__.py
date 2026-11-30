# Auto-Chaldea 桌面界面（PySide6 QML）

import sys

from PySide6.QtWidgets import QApplication

from auto_chaldea.ui.qml_bridge import start_qml_app


# 启动图形界面（QML 重写版，Widgets 版已移除）
def main():
    app = QApplication(sys.argv)
    app.setApplicationName("Auto-Chaldea")

    return start_qml_app(app)


__all__ = ["main"]
