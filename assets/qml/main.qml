import QtQuick
import QtQuick.Controls
import AutoChaldea 1.0
import "components"
import "views"

// 主窗口壳：活动栏 + 侧栏面板 + 详情区（main_window.py 的 QML 版）。
// QSplitter 不再使用：侧栏固定 300px，活动栏点击当前面板收起/展开
ApplicationWindow {
    id: window

    width: 1120
    height: 720
    visible: true
    title: "Auto-Chaldea"
    color: Theme.canvas

    property int currentPanel: 0 // 0 任务 / 1 模板库 / 2 设置
    property bool panelVisible: true

    onClosing: App.shutdown()

    BackgroundCanvas {
        anchors.fill: parent
    }

    ActivityBar {
        id: activityBar

        anchors.left: parent.left
        anchors.top: parent.top
        anchors.bottom: parent.bottom

        onPanelRequested: (index) => {
            // 点击当前面板图标：收起侧栏并取消选中（对照 MainWindow._show_panel）
            if (window.panelVisible && index === window.currentPanel) {
                window.panelVisible = false
                activityBar.checkedIndex = -1
            } else {
                window.panelVisible = true
                window.currentPanel = index
                activityBar.checkedIndex = index
            }
        }
        // 断开确认对话框在阶段 5 接入
        onDisconnectRequested: console.log("disconnect requested")
    }

    Item {
        id: body

        anchors.left: activityBar.right
        anchors.right: parent.right
        anchors.top: parent.top
        anchors.bottom: parent.bottom

        // 侧栏面板栈：同一位置三选一显示
        TaskPanel {
            anchors.top: parent.top
            anchors.bottom: parent.bottom
            anchors.left: parent.left
            visible: window.panelVisible && window.currentPanel === 0
        }
        TemplatesPanel {
            anchors.top: parent.top
            anchors.bottom: parent.bottom
            anchors.left: parent.left
            visible: window.panelVisible && window.currentPanel === 1
        }
        SettingsPanel {
            anchors.top: parent.top
            anchors.bottom: parent.bottom
            anchors.left: parent.left
            visible: window.panelVisible && window.currentPanel === 2
        }

        // 详情区：侧栏可见时右移 300px
        Item {
            id: detailHost

            anchors.top: parent.top
            anchors.bottom: parent.bottom
            anchors.right: parent.right
            anchors.left: parent.left
            anchors.leftMargin: window.panelVisible ? 300 : 0

            TaskDetailView {
                anchors.fill: parent
            }
        }
    }
}
