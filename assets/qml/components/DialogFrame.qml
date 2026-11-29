import QtQuick
import AutoChaldea 1.0
import ".."

// FGO 弹窗底板：与主窗口一致的质感背景（替代两个对话框的
// paintEvent + paint_background）。用作 Dialog 的 background
Item {
    // 弹窗圆角（Dialog 圆角裁剪由使用方 visible 区域控制）
    property real cornerRadius: 10

    TexturedBackground {
        anchors.fill: parent
    }

    // 金色外描边，呼应弹窗按钮
    Rectangle {
        anchors.fill: parent
        color: "transparent"
        radius: cornerRadius
        border.width: 1
        border.color: Theme.goldBorder
    }
}
