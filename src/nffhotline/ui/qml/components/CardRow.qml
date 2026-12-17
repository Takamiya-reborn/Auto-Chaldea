import QtQuick
import QtQuick.Controls
import ".."

// 卡片式树行：常驻金边的奶油卡片 + 引导线（card_tree.drawRow 的 QML 版）。
// 目录行点击仅展开收起；文件行点击选中。右键菜单在 CardTree 层处理
Item {
    id: rowDelegate

    property TreeView treeView

    signal nodeRightClicked(string path, string kind)
    signal nodeSelected(string path, string relpath)

    required property int row
    required property int depth
    required property bool expanded
    required property bool hasChildren
    required property bool isTreeNode
    required property string name
    required property string kind
    required property string path
    required property string relpath
    required property string imagePath
    required property string tooltip

    // 视觉参数（对照旧树配置）
    implicitWidth: 200
    implicitHeight: 32
    readonly property real indent: 18
    readonly property real cardLeft: depth * indent + 1
    readonly property bool isDir: kind === "dir"
    // 选中高亮由 App.selectedTaskPath 驱动（视图内置指针手势已关闭）
    readonly property bool isSelected: kind === "task" && path === App.selectedTaskPath

    HoverHandler {
        id: rowHover
        cursorShape: Qt.PointingHandCursor
    }

    // 引导线：每个祖先层级一条竖线，最后一级出水平肘线连到卡片
    Repeater {
        model: rowDelegate.depth

        Rectangle {
            required property int index
            x: index * rowDelegate.indent + rowDelegate.indent / 2
            y: 0
            width: 1
            height: rowDelegate.height
            color: "#3deedb5a" // 表头亮金 goldText alpha 60
        }
    }
    Rectangle {
        visible: rowDelegate.depth > 0
        x: (rowDelegate.depth - 1) * rowDelegate.indent + rowDelegate.indent / 2
        y: rowDelegate.height / 2
        width: rowDelegate.cardLeft - x
        height: 1
        color: "#3deedb5a"
    }

    // 奶油卡片：选中金边 2px / 悬停与常规金边 1px
    Rectangle {
        id: card
        x: rowDelegate.cardLeft
        y: 1
        width: rowDelegate.width - 8 - rowDelegate.cardLeft
        height: rowDelegate.height - 2
        radius: 6
        border.width: rowDelegate.isSelected ? 2 : 1
        border.color: rowDelegate.isSelected ? Theme.gold : Theme.goldBorder
        gradient: Gradient {
            GradientStop {
                position: 0.0
                color: rowDelegate.isSelected ? Theme.creamSelectedTop
                    : rowHover.hovered ? Theme.creamHoverTop : Theme.creamTop
            }
            GradientStop {
                position: 1.0
                color: rowDelegate.isSelected ? Theme.creamSelectedBottom
                    : rowHover.hovered ? Theme.creamHoverBottom : Theme.creamBottom
            }
        }

        // 图标：目录按展开态切换开合文件夹；模板文件显示缩略图；
        // 任务文件显示字形
        Item {
            id: iconSlot
            x: 6
            y: (parent.height - 24) / 2
            width: 24
            height: 24

            Image {
                visible: rowDelegate.imagePath !== ""
                anchors.fill: parent
                source: rowDelegate.imagePath
                sourceSize: Qt.size(24, 24)
                smooth: true
                mipmap: true
                fillMode: Image.PreserveAspectFit
            }
            Text {
                visible: rowDelegate.isDir
                anchors.centerIn: parent
                text: rowDelegate.expanded ? Icons.folderOpen : Icons.folder
                font.family: Icons.family
                font.pixelSize: 18
                color: Theme.gold
            }
            Text {
                visible: rowDelegate.kind === "task"
                anchors.centerIn: parent
                text: Icons.fileLines
                font.family: Icons.family
                font.pixelSize: 18
                color: Theme.goldText
            }
        }

        Text {
            x: iconSlot.x + iconSlot.width + 6
            y: 0
            width: card.width - (x + 8)
            height: card.height
            text: rowDelegate.name
            elide: Text.ElideRight
            verticalAlignment: Text.AlignVCenter
            renderType: Text.NativeRendering
            font.family: Theme.fontFamily
            font.pixelSize: Theme.treePx
            font.bold: true
            color: rowDelegate.isSelected ? Theme.textOnCream : "#61594d"
        }
    }

    // 目录仅展开 / 收起（Qt 6.11 API：toggleExpanded）；文件行通过
    // nodeSelected 通知选中（行高亮由视图内置 pointerNavigation 维护的
    // currentRow 驱动——它是只读属性，QML 不可直接赋值）；右键交给
    // CardTree 的资源管理器菜单
    TapHandler {
        acceptedButtons: Qt.LeftButton
        onTapped: {
            if (rowDelegate.isDir) {
                rowDelegate.treeView.toggleExpanded(rowDelegate.row)
            } else {
                rowDelegate.nodeSelected(rowDelegate.path, rowDelegate.relpath)
            }
        }
    }
    TapHandler {
        acceptedButtons: Qt.RightButton
        onTapped: {
            rowDelegate.nodeRightClicked(rowDelegate.path, rowDelegate.kind)
        }
    }
}
