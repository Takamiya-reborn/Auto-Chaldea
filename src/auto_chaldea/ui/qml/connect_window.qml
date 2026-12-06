import QtQuick
import QtQuick.Controls
import "components"

// 启动时的设备连接窗口，由 Python 侧先于 main.qml 加载；
// 连接成功后隐藏，设备断开时重新显示。
// 视觉：全奶油胶囊家族，下拉行与按钮行同宽等高、边缘对齐
Window {
    id: connectWindow

    // 断开重连提示语；本窗口内的校验错误
    property string notice: ""
    property string errorMessage: ""

    readonly property bool connecting: App.connectState === "connecting"

    visible: App.connectState !== "ok"
    width: 360
    height: contentColumn.implicitHeight + 30 + 26
    minimumWidth: width
    maximumWidth: width
    title: "连接设备 - Auto-Chaldea"
    color: "#3d76a2"
    // 固定尺寸对话框（无最大化按钮）
    flags: Qt.Dialog | Qt.WindowTitleHint | Qt.WindowCloseButtonHint
        | Qt.MSWindowsFixedSizeDialogHint

    // 点标题栏关闭 = 退出程序（对照旧版 reject）
    onClosing: Qt.quit()

    // 每次弹出都扫一遍模拟器，后续靠刷新按钮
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

        x: 28
        y: 28
        width: parent.width - 56
        spacing: 14

        Text {
            anchors.horizontalCenter: parent.horizontalCenter
            text: Icons.device
            font.family: Icons.family
            font.pixelSize: 42
            color: Theme.accent
        }

        OutlinedText {
            anchors.horizontalCenter: parent.horizontalCenter
            text: "Auto-Chaldea"
            font.pixelSize: 20
            font.weight: Font.ExtraBold
        }

        OutlinedText {
            anchors.horizontalCenter: parent.horizontalCenter
            text: "检测模拟器并连接设备"
            font.pixelSize: Theme.headerPx
            color: "#d9e6ef"
        }

        // 设备下拉（候选 = 扫描到的模拟器）+ 等高方形刷新钮
        Row {
            width: parent.width
            spacing: 12

            ComboBox {
                id: portBox

                width: parent.width - refreshButton.width - parent.spacing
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

                // 白金胶囊，与 PillButton 同款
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
                    anchors.rightMargin: 16  // 避开胶囊圆角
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

                // ComponentBehavior Bound 下 index 必须显式 required，
                // 否则弹层一个条目都渲染不出来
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

                // 弹层用显式 ListView（官方定制模式）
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

            PillButton {
                id: refreshButton

                // 方形图标钮：与下拉框等高对齐
                implicitWidth: 46
                implicitHeight: 46
                glyph: Icons.refresh
                glyphPixelSize: 14
                enabled: !connectWindow.connecting
                onClicked: App.refreshDevices()
            }
        }

        // 状态行：圆点 + 文案（失败信息 / 校验错误 / 断开提示），连接中不显示
        Row {
            anchors.horizontalCenter: parent.horizontalCenter
            spacing: 6

            Rectangle {
                visible: statusText.text !== ""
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

                text: connectWindow.connecting ? ""
                    : App.connectState === "failed" ? App.connectMessage
                    : connectWindow.errorMessage !== "" ? connectWindow.errorMessage
                    : connectWindow.notice
                font.pixelSize: Theme.headerPx
                color: Theme.goldText
            }
        }

        // 连接 / 退出一对等宽胶囊，边缘与上方下拉行对齐
        Row {
            width: parent.width
            spacing: 12

            PillButton {
                text: "连接"
                implicitWidth: (parent.width - parent.spacing) / 2
                enabled: !connectWindow.connecting
                onClicked: connectWindow.tryConnect()
            }
            PillButton {
                text: "退出"
                implicitWidth: (parent.width - parent.spacing) / 2
                onClicked: Qt.quit()
            }
        }
    }

    Connections {
        target: App

        function onConnectFinished(ok, message) {
            // 显隐由 visible 绑定驱动，这里不能手写 visible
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
