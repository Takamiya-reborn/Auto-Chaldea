pragma Singleton

// FA6 Solid 字形单例；字体由 Python 侧注册（见 qml_bridge/__init__.py）
import QtQuick

QtObject {
    readonly property string tasks: "\uf0ca" // fa6s.list-ul
    readonly property string queue: "\uf0ae" // fa6s.list-check
    readonly property string templates: "\uf302" // fa6s.images
    readonly property string settings: "\uf013" // fa6s.gear
    readonly property string plus: "\uf067" // fa6s.plus
    readonly property string arrowUp: "\uf062" // fa6s.arrow-up
    readonly property string arrowDown: "\uf063" // fa6s.arrow-down
    readonly property string trash: "\uf2ed" // fa6s.trash-can
    readonly property string refresh: "\uf2f1" // fa6s.rotate
    readonly property string play: "\uf04b" // fa6s.play
    readonly property string pause: "\uf04c" // fa6s.pause
    readonly property string stop: "\uf04d" // fa6s.stop
    readonly property string next: "\uf04e" // fa6s.forward
    readonly property string device: "\uf3cf" // fa6s.mobile-screen
    readonly property string folder: "\uf07b" // fa6s.folder
    readonly property string folderOpen: "\uf07c" // fa6s.folder-open
    readonly property string fileLines: "\uf15c" // fa6s.file-lines

    // 与 qml_bridge 注册的 FA6 Solid 字体名一致
    readonly property string family: "Font Awesome 6 Free Solid"
}
