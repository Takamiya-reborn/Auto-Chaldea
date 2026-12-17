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
    // 手柄 ⇄ 视图双向同步的防回环守卫（对照 StepTable）
    property bool _syncing: false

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
                treeScroll.openRevealMenu(path, kind)
            }
            onNodeSelected: (path, relpath) => {
                treeScroll.nodeSelected(path, relpath)
            }
        }

        // 视图 → 独立滚动条。手算映射（对照 StepTable）：分母用真实
        // 行程 contentHeight - height，滚到底 position = 1 - size，手柄
        // 下缘精确贴轨道底端——绕开 TreeView visibleArea 分数与实际
        // 行程的偏差（attached 挂法到底会差几个像素）
        function syncBar() {
            if (treeScroll._syncing || tree.contentHeight <= tree.height) {
                return
            }
            treeScroll._syncing = true
            bar.position = tree.contentY
                / (tree.contentHeight - tree.height) * (1 - bar.size)
            treeScroll._syncing = false
        }
        // 除 contentY 外还要盯 contentHeight/height：估算值重建时会瞬时
        // 塌缩，最后一次 contentY 变化若落在塌缩窗口里会被守卫跳过，
        // 手柄就停在中途
        onContentYChanged: syncBar()
        onContentHeightChanged: syncBar()
        onHeightChanged: syncBar()
    }

    // 独立六边形滚动条：叠在树右侧预留的 32px 槽位上（8 视距 + 20 条
    // + 4 间隙），与旧 attached 条的摆放一致
    HexScrollBar {
        id: bar

        anchors.right: parent.right
        anchors.top: parent.top
        anchors.bottom: parent.bottom

        // 手柄长度固定为轨道的 90%（对照 StepTable 语义）；
        // 内容不满一屏时 size=1，由 HexScrollBar 的 noOverflow 整条隐藏
        size: tree.contentHeight > tree.height ? 0.9 : 1

        // 拖动手柄 → 视图。position ∈ [0, 1-size]（手柄顶边占比），
        // 反算滚动比例要除以 (1 - size) 才能覆盖全程
        onPositionChanged: {
            if (treeScroll._syncing) {
                return
            }
            const travel = tree.contentHeight - tree.height
            if (travel > 0 && size < 1) {
                treeScroll._syncing = true
                tree.contentY = position / (1 - size) * travel
                treeScroll._syncing = false
            }
        }
    }

    // 右键菜单：右键 → openRevealMenu 弹出，点菜单项才真正打开资源
    // 管理器。菜单完全由本组件内部处理，不向外发信号——外部若实现
    // 同名 onXxx 处理器会覆盖内部逻辑（QML 实例化绑定优先），旧版把
    // 弹菜单顶掉直接开资源管理器的 bug 即由此而来
    CreamMenu {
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

    function openRevealMenu(path, kind) {
        revealMenu.menuPath = path
        revealMenu.menuKind = kind
        revealMenu.popup()
    }
}
