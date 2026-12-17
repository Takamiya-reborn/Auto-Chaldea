pragma Singleton

// FGO 配色单例：与 common/theme.py 的 FGO dict 保持同步（迁移期两套并存）。
// QSS 写字面值的渐变端点也收编于此。
import QtQuick

QtObject {
    // -- 浅蓝基底 --
    readonly property color canvas: "#7ba9ba"
    readonly property color surface: "#1a3049"
    readonly property color overlay: "#23405c"
    readonly property color selected: "#2c4160"
    readonly property color border: "#0e1a28"
    readonly property color borderStrong: "#8a744a"

    // -- 文字 --
    readonly property color text: "#e8e6df"
    readonly property color textDark: "#16324a"
    readonly property color muted: "#9aa7b5"
    readonly property color textOnCream: "#2c3a57"
    readonly property color goldText: "#eedb5a"
    readonly property color disabledText: "#3d4d5e"

    // -- 强调与状态 --
    readonly property color accent: "#d4b06a"
    readonly property color accentEmphasis: "#b8935a"
    readonly property color brand: "#d4b06a"
    readonly property color success: "#5cbf6e"
    readonly property color successEmphasis: "#3f9e56"
    readonly property color successHover: "#4aab5f"
    readonly property color danger: "#e0564e"
    readonly property color attention: "#d4a13f"
    readonly property color timeout: "#7fa8c9"

    // -- 奶油卡片 --
    readonly property color creamTop: "#f7f2e4"
    readonly property color creamBottom: "#eee5cd"
    readonly property color creamHoverTop: "#fdfaf0"
    readonly property color creamHoverBottom: "#f4ecd8"
    readonly property color creamSelectedTop: "#fffdf4"
    readonly property color creamSelectedBottom: "#f6edd6"

    // -- 金 --
    readonly property color gold: "#d4b06a"
    readonly property color goldBorder: "#b89a5e"
    readonly property color goldDeep: "#8a6f3c"

    // -- 渐变端点 --
    readonly property color runTop: "#e8c97e"
    readonly property color runBottom: "#c99b3f"
    readonly property color stopTop: "#a63a3a"
    readonly property color stopBottom: "#7c2430"
    // 菱形底板（游戏底部菜单同款），焦点区分由使用方压暗表达
    readonly property color diamondPlate: "#d4d9db"
    readonly property color diamondPlateBorder: "#d7b08b"
    readonly property color pillGold: "#dac254"
    // 胶囊按钮统一宽高比（游戏实测：菜单按钮 162×53、轮数快捷键 75×25，均为 3:1）
    readonly property real pillRatio: 3.0
    readonly property color guide: "#4d647f"

    // 主画布横向渐变的 11 个停靠点（DialogFrame 上的浅色遮罩等用）
    readonly property var canvasStops: [
        0.0, "#7ba9ba", 0.1, "#719bb0", 0.2, "#688ea6",
        0.3, "#60839c", 0.4, "#597994", 0.5, "#54718d",
        0.6, "#50708f", 0.7, "#4b7395", 0.8, "#47769c",
        0.9, "#4279a0", 1.0, "#3d76a2"
    ]

    // -- 面板 / 悬停半透明色（原 QSS rgba 字面值）--
    readonly property color panelVeil: "#40ffffff" // rgba(255,255,255,0.25)
    readonly property color panelEdge: "#73ffffff" // rgba(255,255,255,0.45)
    readonly property color hoverNavy: "#b323405c" // rgba(35,64,92,0.7)
    readonly property color hoverVeil: "#59ffffff" // rgba(255,255,255,0.35)

    // -- 通用 token --
    // 未来荧黑 Bold（assets/fonts，qml_bridge 启动时经 QFontDatabase 注册），
    // 对照游戏真身字体 FZZhengHei-DB-GBK，OFL 可随包分发
    readonly property string fontFamily: "Glow Sans SC Normal"
    readonly property int fontPx: 13
    readonly property int headerPx: 12
    readonly property int treePx: 12
    readonly property int animationMs: 200
    readonly property color shadow: "#82122236" // rgba(18,34,54,130) 按钮投影
    readonly property color checkerLight: "#22384f"
    readonly property color checkerDark: "#1a3049"
}
