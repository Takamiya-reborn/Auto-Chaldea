import QtQuick
import ".."
import "../components"

// 侧栏任务树面板：目录树展示 assets/task 下的 YAML 任务
// （views/task_panel.py 的 QML 版）
SidePanel {
    title: "任务"
    refreshVisible: true

    onRefreshRequested: App.refreshTasks()

    CardTree {
        anchors.fill: parent
        model: App.taskModel
        rootPath: App.taskRoot

        onNodeSelected: (path, relpath) => App.selectTask(path, relpath)
        onRevealRequested: (path, kind) => App.revealPath(
            path, kind === "dir", App.taskRoot)
    }
}
