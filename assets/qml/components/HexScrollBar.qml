import QtQuick
import QtQuick.Controls

// FGO 风滚动条：轨道半透明灰，手柄是白底金边细长六边形
// （widgets/hex_scrollbar.py 的 QML 版）。
// 关键差异：Qt Quick 的 ScrollBar 会把 contentItem 直接当作"手柄"——
// 按 position / size 自动移动并缩放它；contentItem 只需把自己画成
// 一个六边形即可，不能再像 QScrollBar 那样在画布内自算轨道几何
ScrollBar {
    id: control

    readonly property int thickness: 20
    readonly property int tipMax: 9
    readonly property int margin: 1
    readonly property color goldColor: "#dac254"
    readonly property color trackColor: "#3c3c3c"

    // 半透明方形轨道，比手柄窄，让手柄凸出来。
    // Control 会把 background 撑满自身，窄轨道用内层矩形画
    background: Item {
        implicitWidth: control.thickness
        implicitHeight: control.thickness

        Rectangle {
            anchors.centerIn: parent
            width: control.thickness - 2 * 3
            height: parent.height
            color: "#803c3c3c"
        }
    }

    // 六边形手柄：ScrollBar 已把本 item 定位/缩放为手柄矩形，
    // 这里直接在自身边界内画六边形 + 投影 + 渐变
    contentItem: Canvas {
        id: handle

        implicitWidth: control.thickness
        onWidthChanged: handle.requestPaint()
        onHeightChanged: handle.requestPaint()
        Component.onCompleted: handle.requestPaint()

        onPaint: {
            const ctx = getContext("2d")
            ctx.reset()
            const w = handle.width
            const h = handle.height
            if (w <= 0 || h <= 0) {
                return
            }
            const tip = Math.min(control.tipMax, Math.max(5, h * 0.22))
            const x0 = control.margin
            const x1 = w - control.margin
            const xc = w / 2

            ctx.beginPath()
            ctx.moveTo(xc, 0)
            ctx.lineTo(x1, tip)
            ctx.lineTo(x1, h - tip)
            ctx.lineTo(xc, h)
            ctx.lineTo(x0, h - tip)
            ctx.lineTo(x0, tip)
            ctx.closePath()

            // 手柄四周正投影：逐层加宽描边、逐层变淡（对照 _draw_shadow）
            for (const [lw, a] of [[2, 100], [4, 70], [6, 40]]) {
                ctx.strokeStyle = "rgba(18,34,54," + a / 255 + ")"
                ctx.lineWidth = lw
                ctx.lineJoin = "round"
                ctx.lineCap = "round"
                ctx.stroke()
            }

            const grad = ctx.createLinearGradient(0, 0, 0, h)
            grad.addColorStop(0, "#ffffff")
            grad.addColorStop(1, "#e3ddc8")
            ctx.fillStyle = grad
            ctx.strokeStyle = control.goldColor
            ctx.lineWidth = 2
            ctx.fill()
            ctx.stroke()
        }
    }
}
