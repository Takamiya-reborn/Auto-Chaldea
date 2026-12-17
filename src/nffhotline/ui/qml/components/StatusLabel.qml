import QtQuick
import ".."

// 状态标签：彩色圆点 + 文字（替代 task_detail 里的 HTML ● span）。
// 文本 = runPrefix + statusText，颜色沿用旧版 goldText
Row {
    id: statusRow

    spacing: 6

    // 圆点：statusColor 为空串时不显示
    Rectangle {
        visible: App.statusColor !== ""
        anchors.verticalCenter: parent.verticalCenter
        width: 8
        height: 8
        radius: 4
        color: App.statusColor
    }

    OutlinedText {
        anchors.verticalCenter: parent.verticalCenter
        text: App.runPrefix + App.statusText
        font.pixelSize: Theme.headerPx
        color: Theme.goldText
    }
}
