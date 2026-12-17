import QtQuick
import ".."
import "../components"

// 设置占位面板（views/settings_panel.py 的 QML 版）
SidePanel {
    title: "设置"

    OutlinedText {
        anchors.centerIn: parent
        text: "设置功能开发中"
        font.pixelSize: Theme.fontPx
    }
}
