import QtQuick
import QtQuick.Layouts
import ".."

pragma ComponentBehavior: Bound

// 最左侧活动栏：菱形底板图标 + 金色选中指示（widgets/activity_bar.py 的
// QML 版）。点击面板图标发 panelRequested；再次点击当前面板由 main.qml
// 收起侧栏并清空选中
Rectangle {
    id: bar

    signal panelRequested(int index)

    // 默认选中任务面板（启动即任务页，对照旧版 set_checked(PANEL_TASKS)）
    property int checkedIndex: 0

    width: 84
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

        implicitWidth: 84
        implicitHeight: 80

        // 焦点策略：选中全亮，未选中在菱形轮廓内叠深色幕压暗
        ActivityDiamond {
            anchors.centerIn: parent
            glyph: button.glyph
            label: button.label
            dimmed: bar.checkedIndex !== button.index
        }

        TapHandler {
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
            index: 2
            glyph: Icons.settings
            label: "设置"
        }
    }
}
