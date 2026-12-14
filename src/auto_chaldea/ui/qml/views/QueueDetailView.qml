import QtQuick
import QtQuick.Controls
import ".."
import "../components"

// 右侧队列详情区域：选中组的条目编排与执行控制
// （布局对照 TaskDetailView：标题、内容列表、底部右对齐操作栏）
Item {
    id: detail

    Column {
        anchors.fill: parent
        anchors.margins: 20
        spacing: 12

        // 文本块收进子 Column：高度由布局引擎算，避免逐项手加导致溢出
        Column {
            id: textBlock
            width: parent.width
            spacing: 12

            OutlinedText {
                text: App.queue.selectedName
                font.pixelSize: 18
                font.weight: Font.ExtraBold
            }

            OutlinedText {
                visible: App.queue.selectedSummary !== ""
                text: App.queue.selectedSummary
                font.pixelSize: Theme.fontPx
            }
        }

        // 条目列表 + 空组占位（居中，对照「请选择任务」空状态）
        Item {
            width: parent.width
            // 2 个间隙：文本块-列表、列表-操作栏
            height: parent.height - textBlock.height - actionBar.height
                    - 2 * parent.spacing

            ListView {
                id: itemsList

                anchors.fill: parent
                model: App.queue.selectedItems
                spacing: 8
                clip: true

                // ---- 长按拖动排序：状态收在视图层（卡片无状态） ----
                // 行距 = 卡片 56 + spacing 8
                readonly property real rowPitch: 64
                property int dragFrom: -1  // 拖拽中的行；-1 = 未拖拽
                property real dragPressY: 0  // 长按起点（content 坐标）
                property real dragDeltaY: 0  // 指针纵向位移（卡片跟随用）
                property int dropIndex: -1  // 插入位指示（0..count）

                function beginDrag(index, contentY) {
                    dragFrom = index
                    dragPressY = contentY
                    dragDeltaY = 0
                    // 拖拽期间接管纵向手势，避免 Flickable 抢点导致中断
                    interactive = false
                    updateDrop(contentY)
                }

                function updateDrag(contentY) {
                    if (dragFrom < 0) {
                        return
                    }
                    dragDeltaY = contentY - dragPressY
                    updateDrop(contentY)
                }

                // 插入位取距指针最近的卡片间隙，并钳制在等待区块内
                // （firstPendingRow 起；运行中/已结束条目不可跨越）
                function updateDrop(contentY) {
                    let k = Math.max(
                        0,
                        Math.min(count, Math.round((contentY + 4) / rowPitch)),
                    )
                    k = Math.max(k, model.firstPendingRow())
                    dropIndex = k
                }

                function endDrag() {
                    interactive = true
                    const from = dragFrom
                    const target = Math.min(dropIndex, count - 1)
                    dragFrom = -1
                    dropIndex = -1
                    dragDeltaY = 0
                    if (from >= 0 && target >= 0 && target !== from) {
                        App.queue.moveItemTo(from, target)
                    }
                }

                ScrollBar.vertical: HexScrollBar {}

                // 插入位指示线（挂在 contentItem 上随内容滚动）
                Rectangle {
                    parent: itemsList.contentItem
                    visible: itemsList.dragFrom >= 0
                    width: itemsList.width
                    height: 3
                    radius: 1.5
                    color: Theme.accent
                    z: 5
                    y: Math.max(2, itemsList.dropIndex * itemsList.rowPitch - 4)
                }

                delegate: Rectangle {
                    id: itemCard

                    required property int index
                    required property string name
                    required property string config
                    required property string status
                    required property string statusText
                    required property string statusColor
                    required property string progressText
                    required property bool isRunning
                    required property bool canRemove

                    width: itemsList.width
                    height: 56
                    radius: 6
                    // 拖拽态：金边描亮 + 上浮，跟随指针纵向位移
                    readonly property bool dragging:
                        itemsList.dragFrom === itemCard.index

                    z: itemCard.dragging ? 10 : 0
                    border.width: itemCard.dragging || itemCard.isRunning ? 2 : 1
                    border.color: itemCard.dragging || itemCard.isRunning
                        ? Theme.accent : Theme.goldBorder
                    transform: Translate {
                        y: itemCard.dragging
                            ? Math.max(
                                -itemCard.index * itemsList.rowPitch,
                                Math.min(
                                    (itemsList.count - 1 - itemCard.index)
                                    * itemsList.rowPitch,
                                    itemsList.dragDeltaY,
                                ),
                            )
                            : 0
                    }

                    // 长按启动拖拽：只覆盖卡片左侧（避开右侧按钮区）。
                    // 按下未移动时 Flickable 不抢点，pressAndHold 正常触发；
                    // 触发后 interactive 已关，后续位移由 MouseArea 接管
                    MouseArea {
                        anchors.fill: parent
                        anchors.rightMargin: 100
                        cursorShape: Qt.OpenHandCursor
                        onPressAndHold: {
                            if (itemCard.status === "pending") {
                                const p = mapToItem(
                                    itemsList.contentItem, mouse.x, mouse.y,
                                )
                                itemsList.beginDrag(itemCard.index, p.y)
                            }
                        }
                        onPositionChanged: {
                            if (itemsList.dragFrom >= 0) {
                                const p = mapToItem(
                                    itemsList.contentItem, mouse.x, mouse.y,
                                )
                                itemsList.updateDrag(p.y)
                            }
                        }
                        onReleased: {
                            if (itemsList.dragFrom >= 0) {
                                itemsList.endDrag()
                            }
                        }
                        // Flickable 抢点（按下即拖的滚动手势）时复位
                        onCanceled: {
                            if (itemsList.dragFrom >= 0) {
                                itemsList.endDrag()
                            }
                        }
                    }
                    gradient: Gradient {
                        GradientStop {
                            position: 0.0
                            color: itemCard.isRunning
                                ? Theme.creamSelectedTop : Theme.creamTop
                        }
                        GradientStop {
                            position: 1.0
                            color: itemCard.isRunning
                                ? Theme.creamSelectedBottom : Theme.creamBottom
                        }
                    }

                    Text {
                        id: numText

                        x: 14
                        width: 24
                        height: parent.height
                        text: itemCard.index + 1
                        horizontalAlignment: Text.AlignHCenter
                        verticalAlignment: Text.AlignVCenter
                        renderType: Text.NativeRendering
                        font.family: Theme.fontFamily
                        font.pixelSize: Theme.fontPx
                        font.bold: true
                        color: Theme.muted
                    }

                    Column {
                        x: numText.x + numText.width + 6
                        width: parent.width - x - statusBlock.width - 110
                        anchors.verticalCenter: parent.verticalCenter
                        spacing: 2

                        Text {
                            width: parent.width
                            text: itemCard.name
                            elide: Text.ElideRight
                            renderType: Text.NativeRendering
                            font.family: Theme.fontFamily
                            font.pixelSize: Theme.fontPx
                            font.bold: true
                            color: Theme.textOnCream
                        }

                        Text {
                            width: parent.width
                            text: itemCard.config
                            renderType: Text.NativeRendering
                            font.family: Theme.fontFamily
                            font.pixelSize: Theme.headerPx
                            color: Theme.muted
                        }
                    }

                    Row {
                        id: statusBlock

                        anchors.right: parent.right
                        anchors.rightMargin: 100
                        anchors.verticalCenter: parent.verticalCenter
                        spacing: 8

                        Text {
                            visible: itemCard.progressText !== ""
                            anchors.verticalCenter: parent.verticalCenter
                            text: itemCard.progressText
                            renderType: Text.NativeRendering
                            font.family: Theme.fontFamily
                            font.pixelSize: Theme.headerPx
                            font.bold: true
                            color: Theme.goldDeep
                        }

                        Text {
                            anchors.verticalCenter: parent.verticalCenter
                            text: itemCard.statusText
                            renderType: Text.NativeRendering
                            font.family: Theme.fontFamily
                            font.pixelSize: Theme.headerPx
                            font.bold: true
                            color: itemCard.statusColor
                        }
                    }

                    // 行内操作：移除（排序已改长按拖动，↑↓ 按钮移除）
                    Item {
                        enabled: itemCard.canRemove
                        anchors.right: parent.right
                        anchors.rightMargin: 10
                        anchors.verticalCenter: parent.verticalCenter
                        width: 26
                        height: 26

                        Rectangle {
                            anchors.fill: parent
                            radius: 6
                            // hoverNavy 的浅一档（alpha 0.7 → 0.4），只轻微软化
                            color: rowActionHover.hovered
                                && parent.enabled ? "#6623405c" : "transparent"
                        }
                        Text {
                            anchors.centerIn: parent
                            text: Icons.trash
                            font.family: Icons.family
                            font.pixelSize: 12
                            color: parent.enabled ? Theme.goldDeep : Theme.disabledText
                        }
                        TapHandler {
                            onTapped: App.queue.removeItem(itemCard.index)
                        }
                        HoverHandler {
                            id: rowActionHover
                            cursorShape: Qt.PointingHandCursor
                        }
                    }
                }
            }

            OutlinedText {
                visible: itemsList.count === 0
                anchors.centerIn: parent
                text: "该队列为空 — 在任务详情页点击「加入队列」把任务排进来"
                font.pixelSize: Theme.fontPx
                color: Theme.muted
            }
        }

        // ---- 操作栏：开始 / 暂停 / 下一步 / 停止 / 清除已结束（右对齐） ----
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
                    text: "开始"
                    glyph: Icons.play
                    enabled: !App.queue.busy
                        && App.queue.hasPending && App.devicePort > 0
                    onClicked: App.queue.start()
                }
                PillButton {
                    text: App.queue.pauseLabel
                    glyph: App.queue.paused ? Icons.play : Icons.pause
                    enabled: App.queue.busy
                    onClicked: App.queue.togglePause()
                }
                PillButton {
                    text: "下一步"
                    glyph: Icons.next
                    enabled: App.queue.busy && !App.queue.skipPending
                    onClicked: App.queue.skipStep()
                }
                PillButton {
                    text: "停止"
                    glyph: Icons.stop
                    enabled: App.queue.busy
                    onClicked: App.queue.stopCurrent()
                }
                PillButton {
                    text: "清除已完成"
                    glyph: Icons.trash
                    onClicked: App.queue.clearFinished()
                }
            }
        }
    }
}
