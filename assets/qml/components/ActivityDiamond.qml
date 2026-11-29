import QtQuick
import ".."

pragma ComponentBehavior: Bound

// FGO 蓝宝石菱形底板 + 字形（icons.py diamond_icon 的 QML 版）：
// 旋转 45° 的圆角方块，白玉渐变 + 上半玻璃高光
Item {
    id: diamond

    property string glyph: ""
    property bool lit: false

    width: 48
    height: 48

    Rectangle {
        id: plate
        anchors.centerIn: parent
        width: 48 * 0.68
        height: width
        rotation: 45
        radius: 48 * 0.08
        border.width: 1
        border.color: diamond.lit ? Theme.pillGold : "#4d5c6b"
        gradient: Gradient {
            GradientStop {
                position: 0.0
                color: diamond.lit ? Theme.diamondTop : Theme.diamondDim
            }
            GradientStop {
                position: 1.0
                color: diamond.lit ? Theme.diamondBottom : Theme.diamondDim
            }
        }

        // 上半部高光，模拟玻璃光泽（裁在菱形上半）
        Rectangle {
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.top: parent.top
            height: parent.height / 2
            radius: parent.radius
            gradient: Gradient {
                GradientStop {
                    position: 0.0
                    color: "#50ffffff" // 白 alpha 80
                }
                GradientStop {
                    position: 1.0
                    color: "#00ffffff"
                }
            }
        }
    }

    Text {
        anchors.centerIn: parent
        text: diamond.glyph
        font.family: Icons.family
        font.pixelSize: 25
        color: diamond.lit ? Theme.textOnCream : "#3d4a60"
    }
}
