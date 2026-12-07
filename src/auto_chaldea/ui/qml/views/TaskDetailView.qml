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

        OutlinedText {
            id: titleLabel
            text: App.taskTitle
            font.pixelSize: 18
            font.weight: Font.ExtraBold
        }

        OutlinedText {
            id: descLabel
            visible: App.taskDesc !== ""
            text: App.taskDesc
            font.pixelSize: Theme.fontPx
            width: parent.width
            wrapMode: Text.WordWrap
        }

        OutlinedText {
            id: troopLabel
            visible: App.taskTroop !== ""
            text: App.taskTroop
            font.pixelSize: Theme.fontPx
            width: parent.width
            wrapMode: Text.WordWrap
        }

        OutlinedText {
            id: mysticLabel
            visible: App.taskMystic !== ""
            text: App.taskMystic
            font.pixelSize: Theme.fontPx
            width: parent.width
            wrapMode: Text.WordWrap
        }

        OutlinedText {
            id: supportLabel
            visible: App.taskSupport !== ""
            text: App.taskSupport
            font.pixelSize: Theme.fontPx
            width: parent.width
            wrapMode: Text.WordWrap
        }

        StepTable {
            width: parent.width
            height: parent.height - titleLabel.height
                    - (descLabel.visible ? descLabel.height : 0)
                    - (troopLabel.visible ? troopLabel.height : 0)
                    - (mysticLabel.visible ? mysticLabel.height : 0)
                    - (supportLabel.visible ? supportLabel.height : 0)
                    - actionBar.height - 4 * 12
        }

        // ---- 操作栏：状态（左） + 执行 / 暂停 / 下一步 / 停止（右） ----
        Row {
            id: actionBar
            width: parent.width
            spacing: 10

            StatusLabel {
                id: statusLabel
                anchors.verticalCenter: parent.verticalCenter
            }

            // 弹性占位：把四个操作按钮推到行尾
            Item {
                height: 1
                width: parent.width - statusLabel.width - buttonsRow.width
                    - 2 * parent.spacing
            }

            Row {
                id: buttonsRow
                anchors.verticalCenter: parent.verticalCenter
                spacing: 10

                PillButton {
                    text: "执行"
                    glyph: Icons.play
                    enabled: !App.running
                    onClicked: App.requestRun()
                }
                PillButton {
                    text: App.pauseLabel
                    glyph: App.paused ? Icons.play : Icons.pause
                    enabled: App.running
                    onClicked: App.togglePause()
                }
                PillButton {
                    text: "下一步"
                    glyph: Icons.next
                    // 防抖：跳步请求未被执行端消费前禁用，防连点重复推进
                    enabled: App.running && !App.skipPending
                    onClicked: App.skipStep()
                }
                PillButton {
                    text: "停止"
                    glyph: Icons.stop
                    enabled: App.running
                    onClicked: App.stopRun()
                }
            }
        }
    }
}
