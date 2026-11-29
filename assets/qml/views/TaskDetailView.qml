import QtQuick
import "../components"

// 右侧任务详情区域（views/task_detail.py 的 QML 版）。
// 阶段 2 骨架：空状态页；标题/表格/操作栏在阶段 3、4 接入
Item {
    id: detail

    // 空状态：图标 + 提示（对照 _build_empty_page）
    Column {
        anchors.centerIn: parent
        spacing: 12

        Text {
            anchors.horizontalCenter: parent.horizontalCenter
            text: Icons.tasks
            font.family: Icons.family
            font.pixelSize: 56
            color: Theme.borderStrong
        }

        OutlinedText {
            anchors.horizontalCenter: parent.horizontalCenter
            text: "请选择任务"
            font.pixelSize: 22
            font.weight: Font.DemiBold
        }

        OutlinedText {
            anchors.horizontalCenter: parent.horizontalCenter
            text: "从左侧任务列表中选择一个任务查看详情"
            font.pixelSize: Theme.fontPx
            font.weight: Font.Medium
        }
    }
}
