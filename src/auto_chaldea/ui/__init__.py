# Auto-Chaldea 桌面界面（PySide6）

import sys

from PySide6.QtWidgets import QApplication

from auto_chaldea.ui.common.theme import apply_theme
from auto_chaldea.ui.main_window import MainWindow
from auto_chaldea.ui.views.connect_dialog import ConnectDialog


# 启动图形界面：--qml 走 QML 重写版（迁移期共存），默认仍为 Widgets
def main():
    app = QApplication(sys.argv)
    app.setApplicationName("Auto-Chaldea")

    if "--qml" in sys.argv:
        from auto_chaldea.ui.qml_bridge import start_qml_app

        return start_qml_app(app)

    apply_theme(app)

    reconnect_port = None
    while True:
        dialog = ConnectDialog(
            initial_port=reconnect_port,
            notice="设备已断开，请重新连接" if reconnect_port else None,
        )
        if dialog.exec() != ConnectDialog.Accepted:
            return 0

        window = MainWindow(device_port=dialog.port())
        disconnected_port = []

        def reopen_connection(port):
            disconnected_port.append(port)
            window.close()

        window.device_disconnected.connect(reopen_connection)
        window.show()
        app.exec()

        if not disconnected_port:
            return 0
        reconnect_port = disconnected_port[0]


__all__ = ["ConnectDialog", "MainWindow", "main"]
