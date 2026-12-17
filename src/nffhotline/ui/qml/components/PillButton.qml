import QtQuick
import QtQuick.Controls
import QtQuick.Effects
import ".."

// FGO 弹窗按钮：白玉渐变 + 金边胶囊（QSS QPushButton[pill="true"] 的
// QML 版），带真实投影与按压回弹动画
AbstractButton {
    id: control

    // 可选的字形图标（FontAwesome 码点，Icons.*）
    property string glyph: ""
    property int glyphPixelSize: 14

    font.family: Theme.fontFamily
    font.pixelSize: Theme.fontPx
    font.weight: Font.DemiBold

    // 高度是唯一缩放档位：宽度按 Theme.pillRatio 定形，
    // 内容过宽时兜底放宽（正常不应触发）
    implicitHeight: 46
    implicitWidth: Math.max(implicitHeight * Theme.pillRatio,
                            contentItem.implicitWidth + 40)
    scale: pressed ? 0.96 : 1.0

    Behavior on scale {
        NumberAnimation {
            duration: 80
            easing.type: Easing.OutQuad
        }
    }

    // contentItem 由 Control 接管布局（不能直接挂 anchors），外面包一层
    // Item 填满可用区，Row 在其中居中——否则内容会偏到按钮左缘外
    contentItem: Item {
        implicitWidth: contentRow.implicitWidth
        implicitHeight: contentRow.implicitHeight

        Row {
            id: contentRow
            anchors.centerIn: parent
            spacing: 6

            Text {
                visible: control.glyph !== ""
                text: control.glyph
                font.family: Icons.family
                font.pixelSize: control.glyphPixelSize
                color: control.enabled ? Theme.textOnCream : Theme.disabledText
                anchors.verticalCenter: parent.verticalCenter
            }
            Text {
                text: control.text
                font: control.font
                renderType: Text.NativeRendering
                color: control.enabled ? Theme.textOnCream : Theme.disabledText
                anchors.verticalCenter: parent.verticalCenter
            }
        }
    }

    background: Item {
        // 底板随高度整体缩放：46px 高时四周留白 6px、圆角 16px
        readonly property int plateMargin: Math.max(3, Math.round(control.height * 0.13))

        Rectangle {
            id: bg
            anchors.fill: parent
            anchors.margins: parent.plateMargin
            radius: control.height * 0.35
            border.width: 2
            border.color:
                !control.enabled ? "#4d5c6b"
                : control.pressed ? "#b3973c"
                : control.hovered ? Theme.accent
                : Theme.pillGold
            gradient: Gradient {
                GradientStop {
                    position: 0.0
                    color: !control.enabled ? "#6b7d90"
                        : control.pressed ? "#efe9d6" : "#ffffff"
                }
                GradientStop {
                    position: 0.55
                    color: !control.enabled ? "#6b7d90"
                        : control.pressed ? "#ddd5bc"
                        : control.hovered ? "#fbf9f1" : "#f7f5ec"
                }
                GradientStop {
                    position: 1.0
                    color: !control.enabled ? "#6b7d90"
                        : control.pressed ? "#ddd5bc"
                        : control.hovered ? "#ece7d4" : "#e3ddc8"
                }
            }
        }
        // 投影参数对照 theme.py：四周均匀扩散正投影 rgba(18,34,54,130)
        MultiEffect {
            source: bg
            anchors.centerIn: bg
            autoPaddingEnabled: true
            shadowEnabled: control.enabled
            shadowBlur: 0.35
            shadowColor: Theme.shadow
            shadowHorizontalOffset: 0
            shadowVerticalOffset: 0
        }
    }

    HoverHandler {
        cursorShape: Qt.PointingHandCursor
    }
}
