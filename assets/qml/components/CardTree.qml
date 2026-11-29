import QtQuick
import QtQuick.Controls
import ".."

// FGO 奶油卡片树：TreeView + CardRow delegate，附六边形滚动条
// 与「在资源管理器中显示」右键菜单（card_tree.py + 各面板菜单的 QML 版）
// 注意 TreeView 自带滚动，外面不能再包 ScrollView
Item {
    id: treeScroll

    property alias model: tree.model
    // 空白处右键 / 非文件节点右键时打开的兜底目录（TASK_DIR 等）
    property string rootPath: ""

    signal revealRequested(string path, string kind)
    // 文件行被选中（任务树带 relpath，模板树 relpath 为空）
    signal nodeSelected(string path, string relpath)

    TreeView {
        id: tree

        anchors.fill: parent
        clip: true
        // 点击全部交给 CardRow 的 TapHandler：内置指针手势也处理树的
        // 展开，与 delegate 双重 toggle 会导致连点目录时开合相抵
        pointerNavigationEnabled: false
        // 缩进与引导线由 CardRow 按 depth 自绘（旧树 18px 逐层缩进）
        rowHeightProvider: () => 32
        // 列宽 = 视口宽（扣除左右边距，卡片左右留白对称；默认取
        // delegate implicitWidth 会导致卡片变窄）
        columnWidthProvider: () => tree.width - tree.leftMargin - tree.rightMargin
        leftMargin: 8
        // 右侧留出滚动条槽位（8 视距 + 20 条 + 4 间隙，对照旧 ScrollBox），
        // 手柄不再压在卡片上
        rightMargin: 32
        topMargin: 6
        bottomMargin: 8

        delegate: CardRow {
            treeView: tree
            onNodeRightClicked: (path, kind) => {
                treeScroll.revealRequested(path, kind)
            }
            onNodeSelected: (path, relpath) => {
                treeScroll.nodeSelected(path, relpath)
            }
        }

        ScrollBar.vertical: HexScrollBar {}
    }

    Menu {
        id: revealMenu
        property string menuPath: ""
        property string menuKind: ""

        MenuItem {
            text: "在资源管理器中显示"
            onTriggered: App.revealPath(
                revealMenu.menuPath,
                revealMenu.menuKind === "dir",
                treeScroll.rootPath
            )
        }
    }

    onRevealRequested: (path, kind) => {
        revealMenu.menuPath = path
        revealMenu.menuKind = kind
        revealMenu.popup()
    }
}
