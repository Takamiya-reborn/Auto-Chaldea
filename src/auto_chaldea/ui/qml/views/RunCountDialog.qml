import QtQuick
import QtQuick.Controls
import ".."
import "../components"

// 加入队列次数选择窗口：加减步进 + 常用轮数快捷键
// （views/run_count_dialog.py 的 QML 版）——独立顶层窗口 + 应用级模态，
// 与旧版 QDialog.exec() 语义一致：打开期间主窗口不可操作，点标题栏
// 关闭 = 取消。打开由 App.enqueueDialogRequested 触发（main.qml 置 visible）
Window {
    id: dialog

    property int count: 1
    property bool useApples: false
    readonly property int minCount: 1
    readonly property int maxCount: 9999

    function clamp(value) {
        return Math.max(minCount, Math.min(maxCount, Math.round(value)))
    }

    // 确认：写入目标队列组（不启动执行，执行在队列页开始）
    function accept() {
        App.confirmEnqueue(dialog.count, dialog.useApples)
        dialog.visible = false
    }

    visible: false
    modality: Qt.ApplicationModal
    width: 400
    height: contentColumn.implicitHeight + 30 + 26
    minimumWidth: width
    maximumWidth: width
    title: "加入队列 - Auto-Chaldea"
    color: "#3d76a2"
    flags: Qt.Dialog | Qt.WindowTitleHint | Qt.WindowCloseButtonHint
        | Qt.MSWindowsFixedSizeDialogHint

    // 点标题栏关闭 = 取消（对照旧版 reject）
    onClosing: dialog.visible = false

    // 每次打开时以上次入队值初始化（Window 没有 Popup 的 aboutToShow）
    onVisibleChanged: {
        if (visible) {
            count = App.queue.lastTotal
            useApples = App.queue.lastUseApples
            appleCheck.checked = App.queue.lastUseApples
        }
    }

    DialogFrame {
        anchors.fill: parent
        cornerRadius: 0
    }

    // 只定位不撑高（垂直锚到窗口会和 height 形成绑环）
    Column {
        id: contentColumn

        x: 32
        y: 30
        width: parent.width - 64
        spacing: 12

        Text {
            anchors.horizontalCenter: parent.horizontalCenter
            text: Icons.play
            font.family: Icons.family
            font.pixelSize: 40
            color: Theme.accent
        }

        OutlinedText {
            anchors.horizontalCenter: parent.horizontalCenter
            text: "加入队列次数"
            font.pixelSize: 18
            font.weight: Font.ExtraBold
        }

        // 步进行：− / 数字 / +
        Row {
            anchors.horizontalCenter: parent.horizontalCenter
            spacing: 16

            // 游戏同款三角步进键：红减左指 / 蓝加右指；
            // 边界值不置灰（游戏行为），越界点击由 clamp 吸收为无操作
            ArrowButton {
                direction: "left"
                text: "−"
                anchors.verticalCenter: parent.verticalCenter
                onClicked: dialog.count = dialog.clamp(dialog.count - 1)
            }

            TextField {
                id: countEdit

                width: 104
                height: 46
                anchors.verticalCenter: parent.verticalCenter
                text: dialog.count
                // Basic 样式默认 leftPadding = padding + 4（左 10 右 6），
                // 居中对齐下文字整体左偏——对称化归零这个漂移
                padding: 6
                leftPadding: 6
                rightPadding: 6
                horizontalAlignment: TextInput.AlignHCenter
                verticalAlignment: TextInput.AlignVCenter
                renderType: TextInput.NativeRendering
                font.family: Theme.fontFamily
                font.pixelSize: 32
                font.weight: Font.ExtraBold
                color: Theme.text
                validator: IntValidator {
                    bottom: dialog.minCount
                    top: dialog.maxCount
                }
                background: Rectangle {
                    radius: 6
                    color: "#24ffffff"
                    border.width: 1
                    border.color: countEdit.activeFocus ? Theme.accent : "#66ffffff"
                }
                onEditingFinished: dialog.count = dialog.clamp(Number(text) || dialog.count)
            }

            ArrowButton {
                direction: "right"
                text: "+"
                anchors.verticalCenter: parent.verticalCenter
                onClicked: dialog.count = dialog.clamp(dialog.count + 1)
            }
        }

        // 常用轮数快捷键（游戏实测：按钮:间距 ≈ 75:21，此处按内容宽 336 收敛为 72:16）
        Row {
            anchors.horizontalCenter: parent.horizontalCenter
            width: parent.width
            spacing: 16

            Repeater {
                model: [1, 3, 5, 10]

                PillButton {
                    required property int modelData

                    // 宽度平分行宽，高度固定 32（比全局胶囊比例更高，视觉更饱满）
                    implicitWidth: (parent.width - 48) / 4
                    implicitHeight: 32
                    text: modelData + " 轮"
                    onClicked: dialog.count = modelData
                }
            }
        }

        // 苹果策略勾选框（QSS runCountDialog QCheckBox 的 QML 版）；
        // repeat 任务没有体力/苹果概念，隐藏（Column 跳过不可见项不占位）
        CheckBox {
            id: appleCheck

            visible: !App.taskIsRepeat

            anchors.horizontalCenter: parent.horizontalCenter
            text: "体力不足时使用苹果继续（优先银苹果）"
            font.family: Theme.fontFamily
            font.pixelSize: Theme.fontPx
            font.weight: Font.DemiBold
            contentItem: Text {
                text: appleCheck.text
                font: appleCheck.font
                renderType: Text.NativeRendering
                color: "#f2ede0"
                verticalAlignment: Text.AlignVCenter
                leftPadding: appleCheck.indicator.width + appleCheck.spacing
            }
            indicator: Rectangle {
                implicitWidth: 18
                implicitHeight: 18
                radius: 4
                x: 0
                y: appleCheck.height / 2 - height / 2
                color: appleCheck.checked ? Theme.pillGold : "#1fffffff"
                border.width: 2
                border.color: appleCheck.checked ? "#ffe9a8"
                    : checkHover.hovered ? Theme.pillGold : "#8cffffff"
            }
            HoverHandler {
                id: checkHover
            }
            onToggled: dialog.useApples = appleCheck.checked
        }

        OutlinedText {
            anchors.horizontalCenter: parent.horizontalCenter
            text: "范围 " + dialog.minCount + " ~ " + dialog.maxCount + " 轮"
            font.pixelSize: Theme.headerPx
            color: Theme.goldText
        }

        Row {
            anchors.horizontalCenter: parent.horizontalCenter
            spacing: 14

            PillButton {
                text: "加入队列"
                onClicked: dialog.accept()
            }
            PillButton {
                text: "取消"
                onClicked: dialog.visible = false
            }
        }
    }
}
