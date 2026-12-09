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

        // 设备下拉（候选 = 扫描到的模拟器）与刷新合并为一枚白金胶囊，
        // 竖线分隔左右两区：左区点开候选列表，右区重新扫描
        Item {
            id: deviceCapsule

            width: parent.width
            height: 46

            readonly property int refreshWidth: 46

            // 胶囊底板（对照 PillButton 留白 6 / 圆角 16）：悬停描边加深、
            // 按下更深，连接中置灰
            Rectangle {
                anchors.fill: parent
                anchors.margins: 6
                radius: 16
                border.width: 2
                border.color: !connectWindow.connecting
                    ? portBox.down ? "#b3973c"
                        : portBox.hovered || refreshZone.hovered
                        ? Theme.accent : Theme.pillGold
                    : "#4d5c6b"
                gradient: Gradient {
                    GradientStop {
                        position: 0.0
                        color: !connectWindow.connecting
                            ? portBox.down ? "#efe9d6" : "#ffffff" : "#6b7d90"
                    }
                    GradientStop {
                        position: 0.55
                        color: !connectWindow.connecting
                            ? portBox.down ? "#ddd5bc"
                                : portBox.hovered || refreshZone.hovered
                                ? "#fbf9f1" : "#f7f5ec" : "#6b7d90"
                    }
                    GradientStop {
                        position: 1.0
                        color: !connectWindow.connecting
                            ? portBox.down ? "#ddd5bc"
                                : portBox.hovered || refreshZone.hovered
                                ? "#ece7d4" : "#e3ddc8" : "#6b7d90"
                    }
                }
            }

            // 弹层展开时把底板下圆角补成直角、两侧金边补直到缝，与弹层
            // 拼成一个大胶囊；填充延续底板同款纵向渐变（取展开区间的
            // 两端色），边框色随悬停/按下联动
            Item {
                visible: portBox.popup.opened
                x: 6
                y: parent.height - 22
                width: parent.width - 12
                height: 16

                Rectangle {
                    anchors.fill: parent
                    gradient: Gradient {
                        GradientStop {
                            position: 0.0
                            color: connectWindow.connecting ? "#6b7d90"
                                : portBox.down ? "#ddd5bc"
                                : portBox.hovered ? "#fbf9f1" : "#f7f5ec"
                        }
                        GradientStop {
                            position: 1.0
                            color: connectWindow.connecting ? "#6b7d90"
                                : portBox.down ? "#ddd5bc"
                                : portBox.hovered ? "#ece7d4" : "#e3ddc8"
                        }
                    }
                }
                Rectangle {
                    width: 2
                    height: parent.height
                    color: connectWindow.connecting ? "#4d5c6b"
                        : portBox.down ? "#b3973c"
                        : portBox.hovered || refreshZone.hovered
                        ? Theme.accent : Theme.pillGold
                }
                Rectangle {
                    x: parent.width - 2
                    width: 2
                    height: parent.height
                    color: connectWindow.connecting ? "#4d5c6b"
                        : portBox.down ? "#b3973c"
                        : portBox.hovered || refreshZone.hovered
                        ? Theme.accent : Theme.pillGold
                }
                Rectangle {
                    anchors.bottom: parent.bottom
                    width: parent.width
                    height: 2
                    color: connectWindow.connecting ? "#4d5c6b"
                        : portBox.down ? "#b3973c"
                        : portBox.hovered || refreshZone.hovered
                        ? Theme.accent : Theme.pillGold
                }
            }

            ComboBox {
                id: portBox

                width: parent.width - parent.refreshWidth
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

                // 背景由外层胶囊承担
                background: null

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
                        // 行高 30 的胶囊条，与胶囊家族同形，无描边
                        radius: 15
                        color: portItem.highlighted ? "#f0e6c8" : "transparent"
                    }
                    highlighted: portBox.highlightedIndex === portItem.index
                }

                // 弹层用显式 ListView（官方定制模式）
                popup: Popup {
                    // 弹层显式挂靠胶囊本体，坐标即胶囊坐标系，杜绝隐式
                    // 重定位；与底板同宽同缘、上下紧贴（底板 inset 6），
                    // 圆角一致；无候选时撑到一行高显示占位文案
                    parent: deviceCapsule
                    x: 6
                    y: deviceCapsule.height - 6
                    width: deviceCapsule.width - 12
                    implicitHeight: Math.min(
                        contentItem.implicitHeight + 8, 240)
                    padding: 4

                    contentItem: Item {
                        implicitHeight: App.deviceList.length === 0
                            ? 30 : list.contentHeight

                        ListView {
                            id: list

                            anchors.fill: parent
                            clip: true
                            implicitHeight: contentHeight
                            model: portBox.delegateModel
                            currentIndex: portBox.highlightedIndex
                        }

                        Text {
                            visible: App.deviceList.length === 0
                            anchors.centerIn: parent
                            text: App.scanning ? "正在扫描模拟器…"
                                : "未检测到设备，请先启动模拟器"
                            font.family: Theme.fontFamily
                            font.pixelSize: Theme.fontPx
                            font.bold: true
                            color: Theme.textOnCream
                            horizontalAlignment: Text.AlignHCenter
                            verticalAlignment: Text.AlignVCenter
                        }
                    }

                    background: Item {
                        // 顶部伸出的圆角矩形容器被裁掉顶弧：弹层顶直角、
                        // 直边金线从缝上延续、底部圆角收尾，与底板拼成
                        // 一个大胶囊
                        clip: true
                        Rectangle {
                            anchors.left: parent.left
                            anchors.right: parent.right
                            anchors.bottom: parent.bottom
                            height: parent.height + 40
                            radius: 16
                            border.width: 2
                            border.color: Theme.pillGold
                            color: "#f7f5ec"
                        }
                    }
                }
            }

            // 竖线分隔：左区下拉、右区刷新
            Rectangle {
                x: parent.width - parent.refreshWidth
                anchors.verticalCenter: parent.verticalCenter
                width: 1
                height: 24
                color: Theme.pillGold
            }

            // 刷新区：图标悬停变色，连接中置灰不可点
            Item {
                id: refreshZone

                readonly property bool hovered: zoneHover.containsMouse

                x: parent.width - parent.refreshWidth
                width: parent.refreshWidth
                height: parent.height

                Text {
                    anchors.centerIn: parent
                    text: Icons.refresh
                    font.family: Icons.family
                    font.pixelSize: 14
                    color: connectWindow.connecting ? Theme.disabledText
                        : refreshZone.hovered ? Theme.accent : Theme.textOnCream
                }

                MouseArea {
                    id: zoneHover

                    anchors.fill: parent
                    enabled: !connectWindow.connecting
                    hoverEnabled: true
                    cursorShape: enabled ? Qt.PointingHandCursor : Qt.ArrowCursor
                    onClicked: App.refreshDevices()
                }
            }
        }

        // 状态行：圆点 + 文案（失败信息 / 校验错误 / 断开提示），连接中不显示。
        // 槽位固定高度 + 单行省略：提示出现/消失不改变布局，窗口尺寸恒定
        Row {
            anchors.horizontalCenter: parent.horizontalCenter
            height: 24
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

                width: contentColumn.width - 20
                anchors.verticalCenter: parent.verticalCenter
                verticalAlignment: Text.AlignVCenter
                elide: Text.ElideRight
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
