import QtQuick
import ".."
import "../components"

// 侧栏队列组面板：批处理队列组列表，头部 ➕ 新建队列
// （布局对照任务面板：SidePanel + 列表，选中组在右侧详情区展示）
SidePanel {
    title: "队列"
    refreshVisible: true
    actionIcon: Icons.plus

    onRefreshRequested: App.queue.addBatch()

    ListView {
        anchors.fill: parent
        model: App.queue.model
        clip: true

        delegate: Rectangle {
            id: batchCard

            required property int index
            required property string name
            required property string summary
            required property bool busy

            width: ListView.view.width
            height: 36
            radius: 6
            // 选中金边 2px / 常规金边 1px（CardRow 同款）
            border.width: batchCard.index === App.queue.selected ? 2 : 1
            border.color: batchCard.index === App.queue.selected
                ? Theme.gold : Theme.goldBorder
            gradient: Gradient {
                GradientStop {
                    position: 0.0
                    color: batchCard.index === App.queue.selected
                        ? Theme.creamSelectedTop
                        : batchHover.hovered ? Theme.creamHoverTop : Theme.creamTop
                }
                GradientStop {
                    position: 1.0
                    color: batchCard.index === App.queue.selected
                        ? Theme.creamSelectedBottom
                        : batchHover.hovered ? Theme.creamHoverBottom : Theme.creamBottom
                }
            }

            TapHandler {
                onTapped: App.queue.selectBatch(batchCard.index)
            }
            HoverHandler {
                id: batchHover
                cursorShape: Qt.PointingHandCursor
            }

            // 运行中圆点
            Rectangle {
                visible: batchCard.busy
                x: 10
                anchors.verticalCenter: parent.verticalCenter
                width: 8
                height: 8
                radius: 4
                color: Theme.accent
            }

            Text {
                x: batchCard.busy ? 24 : 10
                width: parent.width - x - summaryText.width - 40
                height: parent.height
                text: batchCard.name
                elide: Text.ElideRight
                verticalAlignment: Text.AlignVCenter
                renderType: Text.NativeRendering
                font.family: Theme.fontFamily
                font.pixelSize: Theme.treePx
                font.bold: true
                color: "#61594d"
            }

            Text {
                id: summaryText

                anchors.right: deleteButton.left
                anchors.rightMargin: 6
                anchors.verticalCenter: parent.verticalCenter
                text: batchCard.summary
                renderType: Text.NativeRendering
                font.family: Theme.fontFamily
                font.pixelSize: Theme.headerPx
                color: Theme.muted
            }

            // 删除组：default 兜底组与运行中的组隐藏，其余可删
            Item {
                id: deleteButton

                visible: batchCard.name !== "default" && !batchCard.busy
                anchors.right: parent.right
                anchors.rightMargin: 6
                anchors.verticalCenter: parent.verticalCenter
                width: 26
                height: 26

                Rectangle {
                    anchors.fill: parent
                    radius: 6
                    // hoverNavy 的浅一档（alpha 0.7 → 0.4），只轻微软化
                    color: delHover.hovered ? "#6623405c" : "transparent"
                }
                Text {
                    anchors.centerIn: parent
                    text: Icons.trash
                    font.family: Icons.family
                    font.pixelSize: 12
                    color: Theme.goldDeep
                }
                TapHandler {
                    onTapped: App.queue.removeBatch(batchCard.index)
                }
                HoverHandler {
                    id: delHover
                    cursorShape: Qt.PointingHandCursor
                }
            }
        }
    }
}
