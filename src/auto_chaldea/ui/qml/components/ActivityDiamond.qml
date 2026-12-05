import QtQuick
import ".."

pragma ComponentBehavior: Bound

// FGO 菱形底板 + 字形；配色不随选中态变化，焦点由 dimmed 压暗表达
Item {
    id: diamond

    property string glyph: ""
    property string label: ""
    property bool dimmed: false  // true = 未选中，叠深色幕变暗

    width: 48
    height: 48

    Rectangle {
        id: plate
        anchors.centerIn: parent
        width: 48 * 1.2  // 底色接近侧栏背景，靠加大底板找回视觉尺寸
        height: width
        rotation: 45
        radius: 2
        border.width: 2
        border.color: Theme.diamondPlateBorder
        color: Theme.diamondPlate

        // 上半部高光，模拟玻璃光泽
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
        anchors.verticalCenterOffset: diamond.label !== "" ? -8 : 0
        text: diamond.glyph
        font.family: Icons.family
        font.pixelSize: 30
        color: "#2d3fae"
    }

    // 标签叠在菱形下尖上；16px 是 OutlinedText 描边不糊的最小字号
    OutlinedText {
        anchors.horizontalCenter: parent.horizontalCenter
        anchors.verticalCenter: parent.verticalCenter
        anchors.verticalCenterOffset: 16
        visible: diamond.label !== ""
        text: diamond.label
        font.pixelSize: 16
        font.bold: true
    }

    // 压暗幕：盖住整块菱形（含描边与文字），变深而不是变淡
    Rectangle {
        anchors.centerIn: parent
        width: plate.width
        height: plate.height
        rotation: 45
        radius: plate.radius
        color: "#6623405c"
        visible: diamond.dimmed
    }
}
