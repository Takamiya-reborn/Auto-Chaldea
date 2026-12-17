import QtQuick
import ".."

// 描边文字：FGO 金字 + 藏青描边（替代 widgets/outlined_label.py）。
// 描边只在 ≥16px 的大字号上保留——QtQuick 的距离场渲染配描边在小号
// 中文上会发糊；小号改用 NativeRendering（与旧 Widgets 相同的原生
// 渲染），无描边
Text {
    // 描边色默认与旧 OutlinedLabel 一致（藏青 textOnCream）
    property color outlineColor: Theme.textOnCream

    readonly property bool outlined: font.pixelSize >= 16

    color: Theme.goldText
    font.family: Theme.fontFamily
    renderType: outlined ? Text.QtRendering : Text.NativeRendering
    style: outlined ? Text.Outline : Text.Normal
    styleColor: outlineColor
}
