# QML 界面桥接包：engine 启动 + App 门面注册。
# 注意：必须显式 import QtQml / QtQuick / QtQuickControls2 —— Nuitka 通过
# Python import 检测需要打包的 Qt 模块，QML 侧的 import 它看不见；
# 漏掉任一项，冻结包运行时会报 "QtQuick not installed"。

import PySide6.QtQml  # noqa: F401
import PySide6.QtQuick  # noqa: F401
import PySide6.QtQuickControls2  # noqa: F401
import qtawesome  # noqa: F401  QML 直接复用其分发的 FA6 字体文件

from pathlib import Path

from PySide6.QtCore import QUrl
from PySide6.QtQml import QQmlApplicationEngine, qmlRegisterType

from auto_chaldea.ui.qml_bridge.app_controller import AppController
from auto_chaldea.ui.qml_bridge.textured_background_item import TexturedBackgroundItem
from auto_chaldea.utils.paths import QML_MAIN


# qtawesome 自带的 FontAwesome6 Solid 字体，QML 里以 FontLoader 加载
def _fa6_font_url():
    fonts_dir = Path(qtawesome.__file__).resolve().parent / "fonts"
    matches = sorted(fonts_dir.glob("fontawesome6-solid-webfont-*.ttf"))
    if not matches:
        return QUrl()
    return QUrl.fromLocalFile(str(matches[0]))


# QML 界面入口：构造 engine、注册门面与自绘类型后进入事件循环。
# QML 文件从文件系统加载（paths.QML_MAIN），不走 .qrc；Nuitka 靠
# --include-data-dir=assets=assets 打包
def start_qml_app(app) -> int:
    controller = AppController()
    engine = QQmlApplicationEngine()
    qmlRegisterType(TexturedBackgroundItem, "AutoChaldea", 1, 0, "TexturedBackground")
    engine.rootContext().setContextProperty("App", controller)
    engine.rootContext().setContextProperty("IconFontUrl", _fa6_font_url())
    engine.load(str(QML_MAIN))
    if not engine.rootObjects():
        raise RuntimeError("main.qml 加载失败，请检查 assets/qml 目录")
    return app.exec()


__all__ = ["AppController", "start_qml_app"]
