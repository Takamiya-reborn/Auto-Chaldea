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
    property string portInput: App.initialPort > 0 ? String(App.initialPort) : ""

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

    function tryConnect() {
        const text = portInput.trim()
        if (!text) {
            errorMessage = "请输入端口号"
            return
        }
        App.tryConnect(parseInt(text, 10) || 0)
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
            text: "输入模拟器的 ADB 端口号以连接设备"
            font.pixelSize: Theme.headerPx
        }

        TextField {
            id: portEdit

            anchors.horizontalCenter: parent.horizontalCenter
            width: parent.width
            height: 32
            text: connectWindow.portInput
            placeholderText: "例如 5555"
            placeholderTextColor: "#eedb5a"
            horizontalAlignment: TextInput.AlignHCenter
            renderType: TextInput.NativeRendering
            font.family: Theme.fontFamily
            font.pixelSize: Theme.fontPx
            font.bold: true
            color: Theme.text
            enabled: !connectWindow.connecting
            validator: IntValidator {
                bottom: 1
                top: 65535
            }
            background: Rectangle {
                radius: 6
                color: "#b3bcbcbc" // QLineEdit 灰底
                border.width: 1
                border.color: portEdit.activeFocus ? Theme.accent : "#3d5570"
            }
            onTextChanged: connectWindow.portInput = text
            onAccepted: connectWindow.tryConnect()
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
                portEdit.forceActiveFocus()
            }
        }

        function onDeviceDisconnected() {
            connectWindow.notice = "设备已断开，请重新连接"
        }
    }
}
