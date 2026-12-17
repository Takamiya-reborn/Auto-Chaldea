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
    // 尖端夹角（度）：越大越钝。90° 时尖端长约 9px，120° 时约 5.2px
    readonly property real tipAngleDeg: 120
    readonly property int margin: 1
    // 上下留白：金边/投影以路径为中心向两侧扩 lw/2，尖端若顶到
    // Canvas 上下边界，超出部分被裁掉，尖端会被削成平头
    readonly property int pad: 4
    readonly property color goldColor: "#dac254"
    readonly property color trackColor: "#3c3c3c"

    // 无溢出（内容不满一屏）时整条隐藏：使用方在无溢出时把 size
    // 设为 1 即可触发；不绑 visible 以免和滚动条内部逻辑打架
    readonly property bool noOverflow: control.size >= 0.999
    opacity: noOverflow ? 0 : 1
    enabled: !noOverflow

    // 轨道只占中间 80%：上下各留 10% padding。ScrollBar 的
    // resizeContent 用 topPadding + position * availableHeight 定位
    // contentItem，手柄行程与长度随之收缩，正好与轨道两端对齐；
    // 使用方的 position = 滚动比例 * (1 - size) 公式无需改动
    topPadding: control.height * 0.1
    bottomPadding: control.height * 0.1
    // 覆写 Basic 样式的 implicitHeight（其默认值含 padding，而 padding
    // 又依赖 height，会形成 implicitHeight → padding → height →
    // implicitHeight 绑定环）
    implicitWidth: control.thickness
    implicitHeight: control.thickness

    // 半透明方形轨道，比手柄窄，让手柄凸出来。
    // Control 会把 background 撑满自身，窄轨道用内层矩形画
    background: Item {
        implicitWidth: control.thickness
        implicitHeight: control.thickness

        Rectangle {
            anchors.centerIn: parent
            width: control.thickness - 2 * 3
            height: parent.height * 0.8
            color: "#803c3c3c"
        }
    }

    // 六边形手柄：ScrollBar 已把本 item 定位/缩放为 padding 区内的
    // 手柄矩形（行程=轨道 80%），这里直接在自身边界内画六边形 +
    // 投影 + 渐变
    contentItem: Canvas {
        id: handle

        // Canvas 的路径绘制是否开 QPainter 抗锯齿取决于 item 的
        // antialiasing 属性，而 QQuickItem 默认 false——不显式打开，
        // 六边形斜边会全是阶梯毛刺
        antialiasing: true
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
            // 尖端长度由夹角反算：底边半宽 / tan(夹角/2)，
            // 并限制不超过手柄长度的 22%（短手柄防顶穿）
            const x0 = control.margin
            const x1 = w - control.margin
            const xc = w / 2
            // 尖端长度由夹角反算：底边半宽 / tan(夹角/2)，
            // 并限制不超过手柄长度的 22%（短手柄防顶穿）
            const tip = Math.min(
                (x1 - xc) / Math.tan(control.tipAngleDeg * Math.PI / 360),
                Math.max(5, h * 0.22))

            ctx.beginPath()
            ctx.moveTo(xc, pad)
            ctx.lineTo(x1, pad + tip)
            ctx.lineTo(x1, h - pad - tip)
            ctx.lineTo(xc, h - pad)
            ctx.lineTo(x0, h - pad - tip)
            ctx.lineTo(x0, pad + tip)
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
