import QtQuick
import QtQuick.Controls
import ".."

// 侧栏面板框架：半透明白底 + 右缘分隔线 + 标题头（可选刷新按钮）。
// 子内容默认放入 header 下方的填充区
Rectangle {
    id: panel

    property string title: ""
    property bool refreshVisible: false
    // 头部按钮字形：默认刷新；队列面板用作「新建队列」
    property string actionIcon: Icons.refresh
    signal refreshRequested()

    default property alias content: contentHost.data

    width: 300
    color: Theme.panelVeil

    // 右缘分隔线
    Rectangle {
        anchors.top: parent.top
        anchors.bottom: parent.bottom
        anchors.right: parent.right
        width: 1
        color: Theme.panelEdge
    }

    Item {
        id: header
        anchors.top: parent.top
        anchors.left: parent.left
        anchors.right: parent.right
        height: 44

        OutlinedText {
            id: titleLabel
            anchors.left: parent.left
            anchors.leftMargin: 16
            anchors.verticalCenter: parent.verticalCenter
            text: panel.title
            // 与右侧「请选择任务」空状态同一字号字重（22px DemiBold 描边金字）
            font.pixelSize: 22
            font.weight: Font.DemiBold
        }

        // 头部刷新按钮（QSS panelHeaderButton：悬停 navy 底 + 圆角）
        Item {
            visible: panel.refreshVisible
            anchors.right: parent.right
            anchors.rightMargin: 10
            anchors.verticalCenter: parent.verticalCenter
            width: 26
            height: 26

            Rectangle {
                anchors.fill: parent
                radius: 6
                color: refreshHover.hovered ? Theme.hoverNavy : "transparent"
            }
            Text {
                anchors.centerIn: parent
                text: panel.actionIcon
                font.family: Icons.family
                font.pixelSize: 14
                color: Theme.goldText
            }
            TapHandler {
                id: refreshTap
                onTapped: panel.refreshRequested()
            }
            HoverHandler {
                id: refreshHover
                cursorShape: Qt.PointingHandCursor
            }
        }
    }

    // 面板内容区（default property 落点）
    Item {
        id: contentHost
        anchors.top: header.bottom
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.bottom: parent.bottom
    }
}
