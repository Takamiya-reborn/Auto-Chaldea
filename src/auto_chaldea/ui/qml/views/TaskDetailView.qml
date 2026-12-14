import QtQuick
import ".."
import "../components"

// 右侧任务详情区域：标题、步骤表格和执行控制
// （views/task_detail.py 的 QML 版）
Item {
    id: detail

    // ---- 空状态页 ----
    Column {
        visible: !App.taskSelected
        anchors.centerIn: parent
        spacing: 12

        Text {
            anchors.horizontalCenter: parent.horizontalCenter
            text: Icons.tasks
            font.family: Icons.family
            font.pixelSize: 56
            color: Theme.goldText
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

    // ---- 详情页 ----
    Column {
        visible: App.taskSelected
        anchors.fill: parent
        anchors.margins: 20
        spacing: 12

        // 文本块收进子 Column：高度由布局引擎算，避免逐项手加导致溢出
        Column {
            id: textBlock
            width: parent.width
            spacing: 12

            OutlinedText {
                text: App.taskTitle
                font.pixelSize: 18
                font.weight: Font.ExtraBold
            }

            OutlinedText {
                visible: App.taskDesc !== ""
                text: App.taskDesc
                font.pixelSize: Theme.fontPx
                width: parent.width
                wrapMode: Text.WordWrap
            }

            OutlinedText {
                visible: App.taskTroop !== ""
                text: App.taskTroop
                font.pixelSize: Theme.fontPx
                width: parent.width
                wrapMode: Text.WordWrap
            }

            OutlinedText {
                visible: App.taskMystic !== ""
                text: App.taskMystic
                font.pixelSize: Theme.fontPx
                width: parent.width
                wrapMode: Text.WordWrap
            }

            OutlinedText {
                visible: App.taskSupport !== ""
                text: App.taskSupport
                font.pixelSize: Theme.fontPx
                width: parent.width
                wrapMode: Text.WordWrap
            }
        }

        StepTable {
            width: parent.width
            // 2 个间隙：文本块-表格、表格-操作栏
            height: parent.height - textBlock.height - actionBar.height
                    - 2 * parent.spacing
        }

        // ---- 操作栏：仅加入队列（执行统一走队列页） ----
        Item {
            id: actionBar
            width: parent.width
            height: buttonsRow.height

            Row {
                id: buttonsRow
                anchors.right: parent.right
                anchors.verticalCenter: parent.verticalCenter
                spacing: 10

                PillButton {
                    text: "加入队列"
                    glyph: Icons.queue
                    // 入队不占设备，队列忙时也允许
                    enabled: App.taskSelected
                    onClicked: App.requestEnqueue()
                }
            }
        }
    }
}
