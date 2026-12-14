import QtQuick
import QtQuick.Layouts
import ".."

pragma ComponentBehavior: Bound

// 最左侧活动栏：菱形图标，点击发 panelRequested；
// 再次点击当前面板由 main.qml 收起侧栏
Rectangle {
    id: bar

    signal panelRequested(int index)

    // 默认选中任务面板（启动即任务页，对照旧版 set_checked(PANEL_TASKS)）
    property int checkedIndex: 0

    // 100 = 容纳菱形对角线 81.4（48*1.2 方块转 45°）再加两侧 ~9px 边距
    width: 100
    color: Theme.panelVeil

    // 右缘分隔线
    Rectangle {
        anchors.top: parent.top
        anchors.bottom: parent.bottom
        anchors.right: parent.right
        width: 1
        color: Theme.panelEdge
    }

    component PanelButton: Item {
        id: button

        property int index
        property string glyph
        property string label

        implicitWidth: 100
        implicitHeight: 92

        ActivityDiamond {
            anchors.centerIn: parent
            glyph: button.glyph
            label: button.label
            dimmed: bar.checkedIndex !== button.index
            // 按压回弹与常规按钮一致（ArrowButton 同款参数）；缩放只挂
            // 图标，热区保持原尺寸
            scale: tapHandler.pressed ? 0.94 : 1.0

            Behavior on scale {
                NumberAnimation {
                    duration: 80
                    easing.type: Easing.OutQuad
                }
            }
        }

        TapHandler {
            id: tapHandler
            onTapped: bar.panelRequested(button.index)
        }
        HoverHandler {
            cursorShape: Qt.PointingHandCursor
        }
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.topMargin: 14
        anchors.bottomMargin: 14
        spacing: 10

        PanelButton {
            index: 0
            glyph: Icons.tasks
            label: "任务"
        }
        PanelButton {
            index: 1
            glyph: Icons.queue
            label: "队列"
        }
        PanelButton {
            index: 2
            glyph: Icons.templates
            label: "模板"
        }

        // 弹性拉伸：设置贴底（与旧版布局一致）
        Item {
            Layout.fillWidth: true
            Layout.fillHeight: true
        }

        // 设置固定在最底部，面板序号对应 PANEL_SETTINGS
        PanelButton {
            index: 3
            glyph: Icons.settings
            label: "设置"
        }
    }
}
