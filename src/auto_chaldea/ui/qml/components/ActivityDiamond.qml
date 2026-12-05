import QtQuick
import ".."

pragma ComponentBehavior: Bound

// FGO 菱形底板 + 字形（icons.py diamond_icon 的 QML 版）：
// 旋转 45° 的圆角方块，浅灰蓝平板 + 金棕描边 + 上半玻璃高光。
// 配色不随选中态变化：焦点区分由 dimmed 压暗表达——在菱形轮廓内盖
// 一层半透明藏青幕（整体变深），不是 opacity（那是往背景里融、变淡）。
// 文字与压暗幕是底板的兄弟节点（屏幕坐标系内定位），只有无文字的
// 底板本身旋转；压暗幕单独旋转 45° 盖住整块菱形
Item {
    id: diamond

    property string glyph: ""
    property string label: ""
    // 压暗焦点策略：true = 叠深色幕变暗（未选中），false = 全亮（选中）
    property bool dimmed: false

    width: 48
    height: 48

    Rectangle {
        id: plate
        anchors.centerIn: parent
        // 底色接近侧栏背景，靠加大底板找回视觉尺寸
        width: 48 * 1.2
        height: width
        rotation: 45
        radius: 2
        border.width: 2
        border.color: Theme.diamondPlateBorder
        color: Theme.diamondPlate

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
        anchors.verticalCenterOffset: diamond.label !== "" ? -8 : 0
        text: diamond.glyph
        font.family: Icons.family
        font.pixelSize: 30
        color: "#2d3fae"
    }

    // 标签叠在菱形下尖上，配色沿用面板标题「任务」的 OutlinedText 样式。
    // 描边只在该组件 ≥16px 时开启（小号距离场渲染描边发糊），故标签取
    // 16px 拿到与「任务」标题一致的金字 + 藏青描边
    OutlinedText {
        anchors.horizontalCenter: parent.horizontalCenter
        anchors.verticalCenter: parent.verticalCenter
        anchors.verticalCenterOffset: 16
        visible: diamond.label !== ""
        text: diamond.label
        font.pixelSize: 16
        font.bold: true
    }

    // 压暗幕：与底板同尺寸同旋转，盖住整块菱形（含描边与文字），藏青
    // overlay alpha 40%——颜色整体变深，观感是"暗"而不是"淡"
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
