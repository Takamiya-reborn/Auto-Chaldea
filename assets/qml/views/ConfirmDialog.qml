import QtQuick
import QtQuick.Controls
import ".."
import "../components"

// 通用确认窗口（QMessageBox.question 的 QML 版）：
// 当前用于手动断开设备的二次确认。独立顶层窗口 + 应用级模态，
// 点标题栏关闭 = 取消
Window {
    id: dialog

    property string dialogTitle: ""
    property string message: ""
    signal confirmed()

    visible: false
    modality: Qt.ApplicationModal
    width: 340
    height: contentColumn.implicitHeight + 24 + 22
    minimumWidth: width
    maximumWidth: width
    title: dialog.dialogTitle
    color: "#3d76a2"
    flags: Qt.Dialog | Qt.WindowTitleHint | Qt.WindowCloseButtonHint
        | Qt.MSWindowsFixedSizeDialogHint

    // 点标题栏关闭 = 取消（不触发 confirmed）
    onClosing: dialog.visible = false

    DialogFrame {
        anchors.fill: parent
        cornerRadius: 0
    }

    Column {
        id: contentColumn

        x: 28
        y: 24
        width: parent.width - 56
        spacing: 16

        OutlinedText {
            anchors.horizontalCenter: parent.horizontalCenter
            text: dialog.dialogTitle
            font.pixelSize: 18
            font.weight: Font.ExtraBold
        }

        OutlinedText {
            anchors.horizontalCenter: parent.horizontalCenter
            width: parent.width
            horizontalAlignment: Text.AlignHCenter
            text: dialog.message
            font.pixelSize: Theme.fontPx
            wrapMode: Text.WordWrap
        }

        Row {
            anchors.horizontalCenter: parent.horizontalCenter
            width: parent.width
            spacing: 14

            PillButton {
                text: "确定"
                implicitWidth: (parent.width - 14) / 2
                implicitHeight: 38
                onClicked: {
                    dialog.visible = false
                    dialog.confirmed()
                }
            }
            PillButton {
                text: "取消"
                implicitWidth: (parent.width - 14) / 2
                implicitHeight: 38
                onClicked: dialog.visible = false
            }
        }
    }
}
