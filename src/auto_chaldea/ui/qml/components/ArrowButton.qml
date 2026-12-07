import QtQuick
import QtQuick.Controls
import QtQuick.Effects
import ".."

// FGO 步进三角按钮（QSS 无对应，游戏轮数选择框同款）：
// 红色左指 = 减、蓝色右指 = 加，金边圆角三角 + 白色符号
AbstractButton {
    id: control

    // "left" 尖角朝左（减），"right" 尖角朝右（加）
    property string direction: "right"
    property int glyphPixelSize: 11

    font.family: Theme.fontFamily
    font.pixelSize: glyphPixelSize
    font.weight: Font.ExtraBold

    // 底边（朝向数字框的竖边）与数字框齐高：按钮 46，竖向只留 1px
    // 给 2px 描边出界的一半，底边净高 44
    implicitWidth: 34
    implicitHeight: 46
    scale: pressed ? 0.94 : 1.0

    Behavior on scale {
        NumberAnimation {
            duration: 80
            easing.type: Easing.OutQuad
        }
    }

    // 红减 / 蓝加（用户指定色：红 #962835、蓝 #2a69b6）
    readonly property color fill: !enabled ? "#8fa0b0"
        : direction === "left" ? "#962835" : "#2a69b6"

    // 三角内缩：横向留 3px，竖向贴边（1px 容纳描边外扩的一半）；
    // 圆角用固定沿边距离的二次贝塞尔（锐角顶点 arcTo 会炸出长角）
    readonly property real insetX: 3
    readonly property real insetY: 1
    readonly property real cornerCut: 4

    // 符号锚在三角形面积重心附近（距底边 38%），避免压到尖角
    readonly property real glyphCx: direction === "right"
        ? insetX + (width - 2 * insetX) * 0.38
        : width - insetX - (width - 2 * insetX) * 0.38

    // contentItem 由 Control 接管布局，外面包一层 Item（同 PillButton），
    // 符号用 x 定位到三角形面积重心附近
    contentItem: Item {
        implicitWidth: control.glyphPixelSize
        implicitHeight: control.glyphPixelSize + 4

        Text {
            text: control.text
            font: control.font
            renderType: Text.NativeRendering
            color: control.enabled ? "#ffffff" : "#c9d4de"
            x: control.glyphCx - width / 2
            anchors.verticalCenter: parent.verticalCenter
        }
    }

    // 三角底板放 background 槽，保证画在符号文字之下
    background: Item {
        Canvas {
            id: tri

            anchors.fill: parent
            antialiasing: true
            onPaint: {
                // 从 V 沿 V->P 方向取距 V 为 d 的点
                function cut(V, P, d) {
                    var dx = P[0] - V[0], dy = P[1] - V[1]
                    var len = Math.sqrt(dx * dx + dy * dy)
                    return [V[0] + dx / len * d, V[1] + dy / len * d]
                }

                var ctx = getContext("2d")
                ctx.reset()
                var mx = control.insetX, my = control.insetY
                var W = width, H = height
                var pts = control.direction === "right"
                    ? [[mx, my], [W - mx, H / 2], [mx, H - my]]
                    : [[W - mx, my], [mx, H / 2], [W - mx, H - my]]
                // 圆角三角：每个顶点沿两条邻边各退 cornerCut，
                // 二次贝塞尔以顶点为控制点过渡（对任意角度稳定）
                var d = control.cornerCut
                ctx.beginPath()
                for (var i = 0; i < 3; i++) {
                    var V = pts[i], P = pts[(i + 2) % 3], Q = pts[(i + 1) % 3]
                    var a = cut(V, P, d)
                    var b = cut(V, Q, d)
                    if (i === 0) ctx.moveTo(a[0], a[1])
                    else ctx.lineTo(a[0], a[1])
                    ctx.quadraticCurveTo(V[0], V[1], b[0], b[1])
                }
                ctx.closePath()
                ctx.fillStyle = control.fill
                ctx.fill()
                ctx.lineWidth = 2
                ctx.strokeStyle = !control.enabled ? "#4d5c6b"
                    : control.pressed ? "#b3973c"
                    : control.hovered ? Theme.accent : Theme.pillGold
                ctx.stroke()
            }

            Connections {
                target: control
                function onPressedChanged() { tri.requestPaint() }
                function onHoveredChanged() { tri.requestPaint() }
                function onEnabledChanged() { tri.requestPaint() }
            }


            // 投影参数与 PillButton 同款：rgba(18,34,54,130) 均匀扩散
            MultiEffect {
                source: tri
                anchors.centerIn: tri
                autoPaddingEnabled: true
                shadowEnabled: control.enabled
                shadowBlur: 0.35
                shadowColor: Theme.shadow
                shadowHorizontalOffset: 0
                shadowVerticalOffset: 0
            }
        }
    }

    HoverHandler {
        cursorShape: Qt.PointingHandCursor
    }
}
