import QtQuick
import ".."
import "../components"

// 侧栏模板库面板：目录树展示 assets/template 下的模板图像
// （views/templates_panel.py 的 QML 版）
SidePanel {
    title: "模板库"
    refreshVisible: true

    onRefreshRequested: App.refreshTemplates()

    CardTree {
        anchors.fill: parent
        model: App.templateModel
        rootPath: App.templateRoot

        onNodeSelected: (path, relpath) => App.selectTemplate(path)
        onRevealRequested: (path, kind) => App.revealPath(
            path, kind === "dir", App.templateRoot)
    }
}
