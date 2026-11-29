pragma Singleton

// FontAwesome6 Solid 字形单例：码点来自 qtawesome 分发字体
// （fontawesome6-solid-webfont-6.7.2 的 charmap，已逐一核对）。
// QML 中直接用 Text 渲染，hover / 选中变色只是普通属性绑定。
import QtQuick

QtObject {
    readonly property string tasks: "" // fa6s.list-ul
    readonly property string templates: "" // fa6s.images
    readonly property string settings: "" // fa6s.gear
    readonly property string refresh: "" // fa6s.rotate
    readonly property string play: "" // fa6s.play
    readonly property string pause: "" // fa6s.pause
    readonly property string stop: "" // fa6s.stop
    readonly property string next: "" // fa6s.forward
    readonly property string device: "" // fa6s.mobile-screen
    readonly property string disconnect: "" // fa6s.plug-circle-xmark
    readonly property string folder: "" // fa6s.folder
    readonly property string folderOpen: "" // fa6s.folder-open
    readonly property string fileLines: "" // fa6s.file-lines

    // 字体由 Python 侧解析 qtawesome 字体路径后以 IconFontUrl 提供
    readonly property string family: loader.name

    property FontLoader loader: FontLoader {
        source: App.iconFontUrl
    }
}
