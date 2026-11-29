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
    signal disconnectRequested()

    // 默认选中任务面板（启动即任务页，对照旧版 set_checked(PANEL_TASKS)）
    property int checkedIndex: 0

    width: 74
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

        implicitWidth: 74
        implicitHeight: 76

        // 选中指示条（QSS border-left: 3px solid #dac254）
        Rectangle {
            visible: bar.checkedIndex === button.index
            anchors.left: parent.left
            anchors.top: parent.top
            anchors.bottom: parent.bottom
            width: 3
            color: Theme.pillGold
        }

        ActivityDiamond {
            anchors.horizontalCenter: parent.horizontalCenter
            y: 4
            glyph: button.glyph
            lit: bar.checkedIndex === button.index
        }

        Text {
            anchors.horizontalCenter: parent.horizontalCenter
            anchors.bottom: parent.bottom
            anchors.bottomMargin: 5
            text: button.label
            renderType: Text.NativeRendering
            font.family: Theme.fontFamily
            font.pixelSize: 11
            font.bold: true
            color: bar.checkedIndex === button.index ? Theme.goldText : Theme.textOnCream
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
        spacing: 8

        PanelButton {
            index: 0
            glyph: Icons.tasks
            label: "任务"
        }
        PanelButton {
            index: 1
            glyph: Icons.templates
            label: "模板库"
        }

        // 弹性拉伸：断开按钮与设置贴底（与旧版布局一致）
        Item {
            Layout.fillWidth: true
            Layout.fillHeight: true
        }

        // 断开设备：不参与面板选中
        Item {
            implicitWidth: 74
            implicitHeight: 64
            opacity: App.devicePort > 0 ? 1.0 : 0.45

            ActivityDiamond {
                anchors.centerIn: parent
                glyph: Icons.disconnect
                lit: false
            }
            TapHandler {
                onTapped: if (App.devicePort > 0) bar.disconnectRequested()
            }
            HoverHandler {
                cursorShape: App.devicePort > 0 ? Qt.PointingHandCursor : Qt.ArrowCursor
            }
        }

        // 设置固定在最底部，面板序号对应 PANEL_SETTINGS
        PanelButton {
            index: 2
            glyph: Icons.settings
            label: "设置"
        }
    }
}
