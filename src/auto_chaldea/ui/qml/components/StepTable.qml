import QtQuick
import QtQuick.Controls
import ".."

// FGO 奶油底步骤表：6 列（#/步骤/匹配序号/区域/模式/结果）
// （widgets/task_table.py 的 QML 版）。
// 数据模型为单列行模型（QAbstractListModel columnCount=1），整行一个
// delegate，行内按固定偏移排 6 个文本区；整行琥珀金高亮 / 隔行奶油底
// 在 delegate 上实现，与旧表 SelectRows 语义一致。
// 滚动条完全独立于表格外（对照旧 ScrollBox：视图 | 滚动条并排，双向
// 同步），手柄不再与表格边框重叠
Item {
    id: tableHost

    // 同步守卫：防止 视图→手柄→视图 的回环
    property bool _syncing: false
    // 滚动条与表格的间距（对照旧 ScrollBox spacing 4）
    readonly property int barGap: 4
    readonly property int barWidth: 20

    Rectangle {
        id: tableFrame

        anchors.left: parent.left
        anchors.top: parent.top
        anchors.bottom: parent.bottom
        width: parent.width - tableHost.barWidth - tableHost.barGap - 6

        // 数据来自 App.stepModel（StepTableModel）
        color: Theme.creamTop
        border.width: 1
        border.color: Theme.goldBorder
        radius: 6
        // Rectangle.clip 是矩形裁剪，圆角处行背景会探出去，行背景不能
        // 直填到框底；底部衔接见下方 footerCap（表头圆角补块的镜像做法）
        clip: true

        // 列布局（对照旧表 ResizeToContents + 第 1 列 Stretch 的量级）
        readonly property int colNum: 36
        readonly property int colIndex: 84
        readonly property int colRegion: 84
        readonly property int colMode: 64
        readonly property int colResult: 84
        readonly property real rowWidth: tableFrame.width
            - 2 * tableFrame.border.width
        readonly property real colStep: tableFrame.rowWidth
            - colNum - colIndex - colRegion - colMode - colResult
        readonly property int rowPx: 28

        // 底部衔接带跟随的行：视口底缘切到的行（内容不满一屏时越界值钳到
        // 末行）。ceil - 1 = 与底缘相交的行下标；行数用 count 属性——
        // rowCount 是方法，绑定里当属性读得到的是函数引用
        readonly property int bottomRow: Math.min(
            Math.ceil((table.contentY + table.height) / tableFrame.rowPx) - 1,
            App.stepModel.count - 1
        )
        // 隔行底色（偶/奇行），行 delegate 与底部衔接带共用同一组字面值
        readonly property color rowEven: "#f7f2e4"
        readonly property color rowOdd: "#efe7d2"
        // 带色延续行色（执行行则延续琥珀金），行色与圆角区不再断层。
        // 视口底缘超出内容（内容不满一屏，或滚动到底后下方仍有空区）时
        // 底缘没有可衔接的行，用框底色融入空区，避免冒出孤立的行色条
        readonly property color capColor: bottomRow < 0 ? Theme.creamTop
            : table.contentY + table.height > table.contentHeight ? Theme.creamTop
            : bottomRow === App.stepModel.runningRow ? Theme.attention
            : bottomRow % 2 === 0 ? tableFrame.rowEven : tableFrame.rowOdd

        // 表头：藏青底金字（对照 QSS QHeaderView::section）。
        // 底色单独画：上半 radius 5（= 外框 radius 6 - 1px 边框，与外框
        // 圆角同心）、下半方块补齐（只圆上角），贴合外框；HeaderCell
        // 自身透明，只画分隔线与文字
        Rectangle {
            x: 1
            y: 1
            width: tableFrame.rowWidth
            height: 30
            radius: 5
            color: Theme.overlay
        }
        Rectangle {
            x: 1
            y: 16
            width: tableFrame.rowWidth
            height: 15
            color: Theme.overlay
        }

        // 底部衔接带：行背景是方角，clip 是矩形裁剪，直填到框底会从圆角
        // 处探出去——留出 12px 用「radius 5 + 上半方块」的表头镜像做法
        // 补进圆角区（半径同表头：外框 radius - 1px 边框，同心），
        // 颜色跟随 bottomRow，滚动中行色连续无断层
        Rectangle {
            x: 1
            y: tableFrame.height - 13
            width: tableFrame.rowWidth
            height: 12
            radius: 5
            color: tableFrame.capColor
        }
        Rectangle {
            x: 1
            y: tableFrame.height - 13
            width: tableFrame.rowWidth
            height: 6
            color: tableFrame.capColor
        }

        Row {
            id: header

            x: 1
            y: 1
            width: tableFrame.rowWidth
            height: 30
            component HeaderCell: Rectangle {
                property string label: ""
                // 最右格贴近外框金边，再画分隔线会形成双边（看似外描边）
                property bool showRightLine: true
                color: "transparent"
                height: 30
                Rectangle {
                    anchors.left: parent.left
                    anchors.right: parent.right
                    anchors.bottom: parent.bottom
                    height: 2
                    color: Theme.goldBorder
                }
                Rectangle {
                    visible: parent.showRightLine
                    anchors.top: parent.top
                    anchors.bottom: parent.bottom
                    anchors.right: parent.right
                    width: 1
                    color: Theme.border
                }
                Text {
                    anchors.fill: parent
                    anchors.leftMargin: 8
                    anchors.rightMargin: 8
                    verticalAlignment: Text.AlignVCenter
                    horizontalAlignment: Text.AlignHCenter
                    text: parent.label
                    renderType: Text.NativeRendering
                    font.family: Theme.fontFamily
                    font.pixelSize: Theme.treePx
                    font.bold: true
                    color: Theme.goldText
                    elide: Text.ElideRight
                }
            }

            HeaderCell { width: tableFrame.colNum; label: "#" }
            HeaderCell { width: tableFrame.colStep; label: "步骤" }
            HeaderCell { width: tableFrame.colIndex; label: "匹配序号" }
            HeaderCell { width: tableFrame.colRegion; label: "区域" }
            HeaderCell { width: tableFrame.colMode; label: "模式" }
            HeaderCell { width: tableFrame.colResult; label: "结果"; showRightLine: false }
        }

        TableView {
            id: table

            // 左右各缩进 1px 边框：行背景从边框内侧起，否则会盖住左边框
            // （表头/衔接带都从 x=1 起步，行区不缩进会让左边框时断时续）
            anchors.left: parent.left
            anchors.leftMargin: 1
            anchors.right: parent.right
            anchors.rightMargin: 1
            anchors.top: header.bottom
            anchors.bottom: parent.bottom
            // 底部收在衔接带上缘（12px 带子 + 1px 边框）
            anchors.bottomMargin: 13
            clip: true
            model: App.stepModel
            // 只允许快滑/滚轮越界回弹（手柄随之弹性压扁），鼠标拖拽硬停——
            // 不用默认 DragAndDrop，那会让拖拽把整个内容区随意拉出空白
            boundsBehavior: Flickable.OvershootBounds

            rowHeightProvider: () => tableFrame.rowPx
            columnWidthProvider: () => tableFrame.rowWidth

            delegate: Rectangle {
                id: rowDelegate

                required property int row
                required property int num
                required property string stepName
                required property string indexText
                required property string region
                required property string mode
                required property string resultText
                required property string resultColor
                required property bool running

                // 隔行奶油色；执行中整行琥珀金
                color: rowDelegate.running ? Theme.attention
                    : rowDelegate.row % 2 === 0 ? tableFrame.rowEven
                    : tableFrame.rowOdd

                // 行内 6 个文本区：num / step / index / region / mode / result
                component CellText: Text {
                    anchors.top: parent.top
                    anchors.bottom: parent.bottom
                    verticalAlignment: Text.AlignVCenter
                    elide: Text.ElideRight
                    renderType: Text.NativeRendering
                    font.family: Theme.fontFamily
                    font.pixelSize: Theme.treePx
                }

                CellText {
                    x: 0
                    width: tableFrame.colNum
                    horizontalAlignment: Text.AlignHCenter
                    color: rowDelegate.running ? Theme.textOnCream : "#2c3a57"
                    font.bold: rowDelegate.running
                    text: rowDelegate.num
                }
                CellText {
                    x: tableFrame.colNum
                    width: tableFrame.colStep
                    horizontalAlignment: Text.AlignLeft
                    leftPadding: 8
                    color: rowDelegate.running ? Theme.textOnCream : "#2c3a57"
                    font.bold: rowDelegate.running
                    text: rowDelegate.stepName
                }
                CellText {
                    x: tableFrame.colNum + tableFrame.colStep
                    width: tableFrame.colIndex
                    horizontalAlignment: Text.AlignHCenter
                    color: rowDelegate.running ? Theme.textOnCream : "#2c3a57"
                    font.bold: rowDelegate.running
                    text: rowDelegate.indexText
                }
                CellText {
                    x: tableFrame.colNum + tableFrame.colStep + tableFrame.colIndex
                    width: tableFrame.colRegion
                    horizontalAlignment: Text.AlignHCenter
                    color: rowDelegate.running ? Theme.textOnCream : "#2c3a57"
                    font.bold: rowDelegate.running
                    text: rowDelegate.region
                }
                CellText {
                    x: tableFrame.colNum + tableFrame.colStep + tableFrame.colIndex
                        + tableFrame.colRegion
                    width: tableFrame.colMode
                    horizontalAlignment: Text.AlignHCenter
                    color: rowDelegate.running ? Theme.textOnCream : "#2c3a57"
                    font.bold: rowDelegate.running
                    text: rowDelegate.mode
                }
                CellText {
                    x: tableFrame.rowWidth - tableFrame.colResult
                    width: tableFrame.colResult
                    horizontalAlignment: Text.AlignHCenter
                    // 结果列：高亮期间转藏青（对照 set_running_row），常规弱化灰
                    color: rowDelegate.running ? Theme.textOnCream
                        : rowDelegate.resultColor
                    font.bold: rowDelegate.running
                    text: rowDelegate.resultText
                }

                // 列分隔线（浅网格，压在文本区之间）
                Repeater {
                    model: [tableFrame.colNum,
                            tableFrame.colNum + tableFrame.colStep,
                            tableFrame.colNum + tableFrame.colStep + tableFrame.colIndex,
                            tableFrame.colNum + tableFrame.colStep + tableFrame.colIndex
                                + tableFrame.colRegion,
                            tableFrame.rowWidth - tableFrame.colResult]

                    Rectangle {
                        required property int index
                        required property real modelData
                        x: modelData
                        y: 0
                        width: 1
                        height: parent.height
                        color: rowDelegate.running ? "transparent" : "#55ddd2b8"
                    }
                }

                // 底部横向网格线
                Rectangle {
                    anchors.left: parent.left
                    anchors.right: parent.right
                    anchors.bottom: parent.bottom
                    height: 1
                    color: rowDelegate.running ? "transparent" : "#ddd2b8"
                }
            }

            // 视图 → 独立滚动条。position 语义是"手柄顶边占比"，
            // 合法区间 [0, 1-size]（手柄占 [position, position+size]），必须乘
            // (1-size) 才能覆盖全程。弹性越界期间 contentY 短暂越出
            // [0, travel]，position 有意随之越界：Qt 的 visualArea() 会把
            // 手柄压扁再弹回，即列表侧同款"手柄弹性"效果，不做钳制
            function syncBar() {
                if (tableHost._syncing || table.contentHeight <= table.height) {
                    return
                }
                tableHost._syncing = true
                bar.position = table.contentY
                    / (table.contentHeight - table.height) * (1 - bar.size)
                tableHost._syncing = false
            }
            // 除 contentY 外还要盯 contentHeight/height：TableView 的
            // contentHeight 是随行加载滚动更新的估算值，重建时会瞬时
            // 塌缩；若最后一次 contentY 变化落在塌缩窗口里会被上方
            // 守卫跳过，之后 contentHeight 恢复而 contentY 不再变化，
            // 手柄就永远停在中途（滚不到头的假象）
            onContentYChanged: syncBar()
            onContentHeightChanged: syncBar()
            onHeightChanged: syncBar()
        }
    }

    // 独立滚动条：在表格框之外（对照旧 ScrollBox 的外挂六边形条）。
    // 拖动 → 视图；视图滚动 → 手柄（table.onContentYChanged），守卫防回环
    HexScrollBar {
        id: bar

        anchors.right: parent.right
        anchors.rightMargin: 6
        anchors.top: tableFrame.top
        anchors.bottom: tableFrame.bottom
        width: tableHost.barWidth

        // 手柄长度固定为轨道的 90%，不随内容行数缩放（对照旧版固定观感）；
        // 内容不满一屏时撑满整条（span=0，对照 widgets 版语义）
        size: table.contentHeight > table.height ? 0.9 : 1

        // 拖动手柄 → 视图。position ∈ [0, 1-size]（手柄顶边占比），
        // 反算视图滚动比例要除以 (1-size) 才能覆盖全程
        onPositionChanged: {
            if (tableHost._syncing) {
                return
            }
            const travel = table.contentHeight - table.height
            if (travel > 0 && size < 1) {
                tableHost._syncing = true
                table.contentY = position / (1 - size) * travel
                tableHost._syncing = false
            }
        }
    }
}
