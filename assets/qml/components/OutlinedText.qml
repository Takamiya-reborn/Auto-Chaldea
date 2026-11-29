import QtQuick
import ".."

// 描边文字：FGO 金字 + 藏青描边（替代 widgets/outlined_label.py 的
// 8 方向偏移描边；QML 原生 Text.Outline 一行搞定）
Text {
    // 描边色默认与旧 OutlinedLabel 一致（藏青 textOnCream）
    property color outlineColor: Theme.textOnCream

    color: Theme.goldText
    font.family: Theme.fontFamily
    style: Text.Outline
    styleColor: outlineColor
}
