# QML 界面桥接包：engine 启动 + App 门面注册。
# 注意：必须显式 import QtQml / QtQuick / QtQuickControls2 —— Nuitka 通过
# Python import 检测需要打包的 Qt 模块，QML 侧的 import 它看不见；
# 漏掉任一项，冻结包运行时会报 "QtQuick not installed"。

import PySide6.QtQml  # noqa: F401
import PySide6.QtQuick  # noqa: F401
import PySide6.QtQuickControls2  # noqa: F401
import qtawesome  # noqa: F401  QML 直接复用其分发的 FA6 字体文件

from pathlib import Path

from PySide6.QtGui import QFontDatabase, QIcon
from PySide6.QtQml import QQmlApplicationEngine, qmlRegisterType
from PySide6.QtQuickControls2 import QQuickStyle

from nffhotline.ui.qml_bridge.app_controller import AppController
from nffhotline.ui.qml_bridge.textured_background_item import TexturedBackgroundItem
from nffhotline.utils.paths import ASSETS_DIR, APP_ICON, QML_CONNECT, QML_MAIN


# 把 qtawesome 分发的 FontAwesome6 Solid 字体注册进 QFontDatabase，
# QML 侧 Icons 单例以 family 名 "Font Awesome 6 Free Solid" 直接引用。
# 字体注册必须发生在 engine.load 之前
def _register_fa6_font():
    fonts_dir = Path(qtawesome.__file__).resolve().parent / "fonts"
    for match in sorted(fonts_dir.glob("fontawesome6-solid-webfont-*.ttf")):
        QFontDatabase.addApplicationFont(str(match))
        return


# 注册 assets/fonts 下的自备字体（未来荧黑 Bold，OFL 可随包分发），
# QML 侧 Theme.fontFamily 以 family 名引用（"Glow Sans SC Normal"）
def _register_app_fonts():
    fonts_dir = ASSETS_DIR / "fonts"
    if not fonts_dir.is_dir():
        return
    for match in sorted(fonts_dir.glob("*.otf")):
        QFontDatabase.addApplicationFont(str(match))


# QML 界面入口：两阶段加载（对照旧版先弹 ConnectDialog 的流程）——
# 先加载连接窗口，连接成功后再加载主窗口。每个都是根 Window（嵌套
# Window 在父窗口隐藏时不显示）。QML 文件从文件系统加载，不走 .qrc；
# Nuitka 靠 --include-data-dir=src/nffhotline/ui/qml=nffhotline/ui/qml 打包
def start_qml_app(app) -> int:
    # 全部控件自绘定制（ScrollBar/Dialog background 等），
    # Windows 默认 native 样式不支持 customization，必须显式 Basic
    QQuickStyle.setStyle("Basic")
    # 应用级窗口图标：连接窗口 / 主窗口两个根 Window 都走这个默认值
    if APP_ICON.is_file():
        app.setWindowIcon(QIcon(str(APP_ICON)))
    _register_fa6_font()
    _register_app_fonts()
    controller = AppController()
    engine = QQmlApplicationEngine()
    # controller / engine 挂到 app 属性上保活：Python 局部引用一旦被
    # 回收，上下文属性 App 会变 null（绑定重估时报 Cannot read
    # property '...' of null）；与 theme.py 保存投影过滤器同一手法
    app.setProperty("qmlController", controller)
    app.setProperty("qmlEngine", engine)
    qmlRegisterType(TexturedBackgroundItem, "NFFHotline", 1, 0, "TexturedBackground")
    engine.rootContext().setContextProperty("App", controller)

    _main_loaded = False

    def _load_main(ok, _message):
        # 连接成功后加载主窗口（根 Window，visible 绑定此时为 true）。
        # 只加载一次：断开重连会再次 emit connectFinished，重复 load
        # 会每次新建一个根 Window，表现为主窗口越连越多
        nonlocal _main_loaded
        if ok and not _main_loaded:
            engine.load(str(QML_MAIN))
            if not engine.rootObjects():
                raise RuntimeError("main.qml 加载失败，请检查 ui/qml 目录")
            _main_loaded = True

    controller.connectFinished.connect(_load_main)

    engine.load(str(QML_CONNECT))
    if not engine.rootObjects():
        raise RuntimeError("connect_window.qml 加载失败，请检查 ui/qml 目录")
    # controller 挂到 engine 名下且在窗口之后销毁：engine 析构按子对象
    # 顺序进行，controller 后建后删，退出阶段绑定重估时 App 不会变 null
    controller.setParent(engine)
    return app.exec()


__all__ = ["AppController", "start_qml_app"]
