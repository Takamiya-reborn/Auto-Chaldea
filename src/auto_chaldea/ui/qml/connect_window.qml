import QtQuick
import QtQuick.Controls
import "components"

// 启动时的设备连接窗口：独立顶层窗口（旧版 QDialog 流程——先连接、
// 连接成功才进主界面）。adb 连接异步执行（App.tryConnect →
// ConnectWorker），不再阻塞 GUI 线程。
// 本文件作为根 Window 由 Python 侧先于 main.qml 加载；连接成功后
// 隐藏（绑定翻转），设备断开时重新显示。用户点标题栏关闭 = 退出
Window {
    id: connectWindow

    // 断开重连提示语；本窗口内的校验错误
    property string notice: ""
    property string errorMessage: ""

    readonly property bool connecting: App.connectState === "connecting"

    visible: App.connectState !== "ok"
    width: 380
    height: contentColumn.implicitHeight + 32 + 28
    minimumWidth: width
    maximumWidth: width
    title: "连接设备 - Auto-Chaldea"
    color: "#3d76a2"
    // 固定尺寸对话框（无最大化按钮）
    flags: Qt.Dialog | Qt.WindowTitleHint | Qt.WindowCloseButtonHint
        | Qt.MSWindowsFixedSizeDialogHint

    // 点标题栏关闭 = 退出程序（对照旧版 reject）
    onClosing: Qt.quit()

    // 窗口每次弹出（含断开重连）都扫一遍模拟器（首扫；后续靠刷新按钮）
    onVisibleChanged: if (visible) App.refreshDevices()

    function tryConnect() {
        if (portBox.currentIndex < 0) {
            errorMessage = "未检测到模拟器，请先启动模拟器"
            return
        }
        App.tryConnect(portBox.model[portBox.currentIndex].port)
    }

    DialogFrame {
        anchors.fill: parent
        cornerRadius: 0
    }

    // 只定位不撑高（垂直锚到窗口会和 height 形成绑环）
    Column {
        id: contentColumn

        x: 32
        y: 32
        width: parent.width - 64
        spacing: 12

        Text {
            anchors.horizontalCenter: parent.horizontalCenter
            text: Icons.device
            font.family: Icons.family
            font.pixelSize: 44
            color: Theme.accent
        }

        OutlinedText {
            anchors.horizontalCenter: parent.horizontalCenter
            text: "Auto-Chaldea"
            font.pixelSize: 18
            font.weight: Font.ExtraBold
        }

        OutlinedText {
            anchors.horizontalCenter: parent.horizontalCenter
            text: "检测模拟器并连接设备"
            font.pixelSize: Theme.headerPx
        }

        // 设备选择（Aya 同款）：下拉候选 = 扫描到的模拟器，显示型号名。
        // 不可编辑、不自动重扫（避免每次展开都闪检测提示），后启动的
        // 模拟器点旁边刷新按钮重扫。与下方按钮行同规格：高 46、
        // 视觉区四周内缩 6 的胶囊底、间距统一 14
        Row {
            anchors.horizontalCenter: parent.horizontalCenter
            width: parent.width
            spacing: 14

            ComboBox {
                id: portBox

                width: parent.width - 60
                height: 46
                enabled: !connectWindow.connecting
                model: App.deviceList
                textRole: "name"
                font.family: Theme.fontFamily
                font.pixelSize: Theme.fontPx
                font.bold: true

                contentItem: Text {
                    text: portBox.displayText
                    horizontalAlignment: Text.AlignHCenter
                    font: portBox.font
                    color: Theme.textOnCream
                    elide: Text.ElideRight
                    verticalAlignment: Text.AlignVCenter
                }

                // 白金胶囊（PillButton 同款）：白玉渐变 + 金边 + 悬停态
                background: Rectangle {
                    anchors.fill: parent
                    anchors.margins: 6
                    radius: 16
                    border.width: 2
                    border.color: portBox.down || portBox.activeFocus
                        ? "#b3973c"
                        : portBox.hovered ? Theme.accent : Theme.pillGold
                    gradient: Gradient {
                        GradientStop {
                            position: 0.0
                            color: portBox.down ? "#efe9d6" : "#ffffff"
                        }
                        GradientStop {
                            position: 0.55
                            color: portBox.down ? "#ddd5bc"
                                : portBox.hovered ? "#fbf9f1" : "#f7f5ec"
                        }
                        GradientStop {
                            position: 1.0
                            color: portBox.down ? "#ddd5bc"
                                : portBox.hovered ? "#ece7d4" : "#e3ddc8"
                        }
                    }
                }

                indicator: Text {
                    anchors.right: parent.right
                    // 背景胶囊四周内缩 6,再留呼吸空间
                    anchors.rightMargin: 16
                    anchors.verticalCenter: parent.verticalCenter
                    text: "▾"
                    font.pixelSize: 14
                    font.bold: true
                    color: Theme.textOnCream
                }

                HoverHandler {
                    cursorShape: connectWindow.connecting
                        ? Qt.ArrowCursor : Qt.PointingHandCursor
                }

                // index 必须显式 required：本文件开了 ComponentBehavior
                // Bound，delegate 里未限定的 index 访问会在 delegate 创建
                // 时报错——表现为弹层一个条目都渲染不出来（空列表）
                delegate: ItemDelegate {
                    id: portItem

                    required property int index
                    required property var modelData

                    width: ListView.view.width
                    height: 30
                    contentItem: Text {
                        text: portItem.modelData.name
                        horizontalAlignment: Text.AlignHCenter
                        font.family: Theme.fontFamily
                        font.pixelSize: Theme.fontPx
                        font.bold: true
                        color: Theme.textOnCream
                        elide: Text.ElideRight
                        verticalAlignment: Text.AlignVCenter
                    }
                    background: Rectangle {
                        radius: 4
                        color: portItem.highlighted ? "#f0e6c8" : "transparent"
                        border.width: portItem.highlighted ? 1 : 0
                        border.color: Theme.accent
                    }
                    highlighted: portBox.highlightedIndex === portItem.index
                }

                // 弹层用显式 ListView（官方定制模式）：delegateModel 保证
                // delegate 正常实例化，contentHeight 撑起弹层高度
                popup: Popup {
                    y: portBox.height + 2
                    width: portBox.width
                    implicitHeight: Math.min(
                        contentItem.implicitHeight + 8, 240)
                    padding: 4

                    contentItem: ListView {
                        clip: true
                        implicitHeight: contentHeight
                        model: portBox.delegateModel
                        currentIndex: portBox.highlightedIndex
                    }

                    background: Rectangle {
                        radius: 6
                        border.width: 2
                        border.color: Theme.pillGold
                        color: "#f7f5ec"
                    }
                }
            }

            // 手动刷新：重扫模拟器列表（不自动重扫，避免展开下拉闪提示）。
            // 图标款 PillButton，与下方按钮同一胶囊规格
            PillButton {
                glyph: Icons.refresh
                glyphPixelSize: 14
                implicitWidth: 46
                implicitHeight: 46
                enabled: !connectWindow.connecting
                onClicked: App.refreshDevices()
            }
        }

        // 状态行：圆点 + 文案（连接中 / 失败信息 / 校验错误 / 断开提示）
        Row {
            anchors.horizontalCenter: parent.horizontalCenter
            spacing: 6

            Rectangle {
                visible: statusText.text !== "" && !connectWindow.connecting
                    || connectWindow.connecting
                anchors.verticalCenter: parent.verticalCenter
                width: 8
                height: 8
                radius: 4
                color: connectWindow.connecting ? Theme.goldText
                    : App.connectState === "failed"
                    || connectWindow.errorMessage !== ""
                    ? Theme.danger : Theme.attention
            }

            OutlinedText {
                id: statusText

                text: connectWindow.connecting ? "连接中…"
                    : App.connectState === "failed" ? App.connectMessage
                    : connectWindow.errorMessage !== "" ? connectWindow.errorMessage
                    : connectWindow.notice
                font.pixelSize: Theme.headerPx
                color: Theme.goldText
            }
        }

        Row {
            anchors.horizontalCenter: parent.horizontalCenter
            width: parent.width
            spacing: 14

            PillButton {
                text: connectWindow.connecting ? "连接中…" : "连接"
                implicitWidth: (parent.width - 14) / 2
                implicitHeight: 46
                enabled: !connectWindow.connecting
                onClicked: connectWindow.tryConnect()
            }
            PillButton {
                text: "退出"
                implicitWidth: (parent.width - 14) / 2
                implicitHeight: 46
                onClicked: Qt.quit()
            }
        }
    }

    Connections {
        target: App

        function onConnectFinished(ok, message) {
            // 显隐由 visible 绑定（connectState 翻转）驱动，这里不能手写
            // visible，否则绑定被破坏、断开后窗口不会再弹出
            connectWindow.errorMessage = ""
            if (!ok) {
                portBox.forceActiveFocus()
            }
        }

        function onDeviceListChanged() {
            // 只有一台模拟器时自动选中，省一次点击
            if (portBox.currentIndex < 0 && App.deviceList.length === 1) {
                portBox.currentIndex = 0
            }
        }

        function onDeviceDisconnected() {
            connectWindow.notice = "设备已断开，请重新连接"
        }
    }
}
