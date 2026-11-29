pragma Singleton

// FontAwesome6 Solid 字形单例：码点来自 qtawesome 分发字体
// （fontawesome6-solid-webfont-6.7.2 的 charmap，已逐一核对）。
// QML 中直接用 Text 渲染，hover / 选中变色只是普通属性绑定。
//
// 字体文件由 Python 侧用 QFontDatabase 注册（qml_bridge/__init__.py），
// family 名为该字体注册后的真实名称；这里不引用上下文属性——
// qmldir 单例对 rootContext 属性的可见性不可靠。
import QtQuick

QtObject {
    readonly property string tasks: "\uf0ca" // fa6s.list-ul
    readonly property string templates: "\uf302" // fa6s.images
    readonly property string settings: "\uf013" // fa6s.gear
    readonly property string refresh: "\uf2f1" // fa6s.rotate
    readonly property string play: "\uf04b" // fa6s.play
    readonly property string pause: "\uf04c" // fa6s.pause
    readonly property string stop: "\uf04d" // fa6s.stop
    readonly property string next: "\uf04e" // fa6s.forward
    readonly property string device: "\uf3cf" // fa6s.mobile-screen
    readonly property string disconnect: "\ue560" // fa6s.plug-circle-xmark
    readonly property string folder: "\uf07b" // fa6s.folder
    readonly property string folderOpen: "\uf07c" // fa6s.folder-open
    readonly property string fileLines: "\uf15c" // fa6s.file-lines

    // 与 qml_bridge 注册的 FA6 Solid 字体名一致
    readonly property string family: "Font Awesome 6 Free Solid"
}
