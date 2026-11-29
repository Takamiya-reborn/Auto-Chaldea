import QtQuick
import "../components"

// 侧栏任务树面板（views/task_panel.py 的 QML 版）。
// 阶段 2 骨架：只搭面板框架，卡片树在阶段 3 接入
SidePanel {
    title: "任务"
    refreshVisible: true
    refreshTooltip: "重新加载任务"

    onRefreshRequested: App.refreshTasks()
}
