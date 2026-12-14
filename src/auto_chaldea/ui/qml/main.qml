import QtQuick
import QtQuick.Controls
import AutoChaldea 1.0
import "components"
import "views"

// 双窗口结构（对照旧版流程）：根为主窗口，连接成功（visible 绑定翻转）
// 前保持隐藏；连接窗口是嵌套的独立顶层 Window，未连接时显示。
// QQmlApplicationEngine 对显式声明的 visible 绑定不做 auto-show 覆盖
ApplicationWindow {
    id: window

    visible: App.connectState === "ok"
    width: 1280
    height: 720
    // 详情区 = 窗口宽 - 活动栏 - 侧栏 300，小于 1280 时操作按钮行
    // （约 582px）会超出详情内容区，故锁定最小尺寸
    minimumWidth: 1280
    minimumHeight: 720
    title: "Auto-Chaldea"
    color: Theme.canvas

    property int currentPanel: 0 // 0 任务 / 1 队列 / 2 模板 / 3 设置
    property bool panelVisible: true

    // 连接窗口（connect_window.qml）由 Python 侧先行加载；
    // 连接成功后本窗口经 visible 绑定自动显示
    onClosing: {
        App.shutdown()
        Qt.quit()
    }

    BackgroundCanvas {
        anchors.fill: parent
    }

    ActivityBar {
        id: activityBar

        anchors.left: parent.left
        anchors.top: parent.top
        anchors.bottom: parent.bottom

        onPanelRequested: (index) => {
            // 点击当前面板图标：仅收起侧栏，tab 选中态保持不变（再次点击
            // 原地恢复展开）；切换到其他面板才更新选中态
            if (window.panelVisible && index === window.currentPanel) {
                window.panelVisible = false
            } else {
                window.panelVisible = true
                window.currentPanel = index
                activityBar.checkedIndex = index
            }
        }
    }

    Item {
        id: body

        anchors.left: activityBar.right
        anchors.right: parent.right
        anchors.top: parent.top
        anchors.bottom: parent.bottom

        // 侧栏面板栈：同一位置四选一显示
        TaskPanel {
            anchors.top: parent.top
            anchors.bottom: parent.bottom
            anchors.left: parent.left
            visible: window.panelVisible && window.currentPanel === 0
        }
        QueuePanel {
            anchors.top: parent.top
            anchors.bottom: parent.bottom
            anchors.left: parent.left
            visible: window.panelVisible && window.currentPanel === 1
        }
        TemplatesPanel {
            anchors.top: parent.top
            anchors.bottom: parent.bottom
            anchors.left: parent.left
            visible: window.panelVisible && window.currentPanel === 2
        }
        SettingsPanel {
            anchors.top: parent.top
            anchors.bottom: parent.bottom
            anchors.left: parent.left
            visible: window.panelVisible && window.currentPanel === 3
        }

        // 详情区：侧栏可见时右移 300px；模板面板切模板放大图，
        // 其余面板显示任务详情（对照 _detail_by_panel 映射）
        Item {
            id: detailHost

            anchors.top: parent.top
            anchors.bottom: parent.bottom
            anchors.right: parent.right
            anchors.left: parent.left
            anchors.leftMargin: window.panelVisible ? 300 : 0

            TaskDetailView {
                anchors.fill: parent
                visible: window.currentPanel === 0 || window.currentPanel === 3
            }
            QueueDetailView {
                anchors.fill: parent
                visible: window.currentPanel === 1
            }
            TemplateDetailView {
                anchors.fill: parent
                visible: window.currentPanel === 2
            }
        }
    }

    // ---- 加入队列对话框（App.requestEnqueue 校验通过后弹出）----
    RunCountDialog {
        id: runCountDialog
    }

    Connections {
        target: App

        function onEnqueueDialogRequested() {
            runCountDialog.visible = true
        }
    }
}
