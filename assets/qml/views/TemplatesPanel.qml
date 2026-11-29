import QtQuick
import "../components"

// 侧栏模板库面板（views/templates_panel.py 的 QML 版）。
// 阶段 2 骨架：只搭面板框架，卡片树在阶段 3 接入
SidePanel {
    title: "模板库"
    refreshVisible: true
    refreshTooltip: "重新扫描模板"

    onRefreshRequested: App.refreshTemplates()
}
