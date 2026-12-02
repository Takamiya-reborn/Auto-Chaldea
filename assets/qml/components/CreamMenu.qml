import QtQuick
import QtQuick.Controls
import ".."

// 奶油风悬浮菜单：金边奶油底 + 悬停淡金高亮，与卡片树同款观感。
// Basic 样式的默认 Menu 在 Windows 上是白底原生相，必须整体自绘
Menu {
    id: menu

    implicitWidth: 180
    padding: 4

    background: Rectangle {
        radius: 6
        color: Theme.creamTop
        border.color: Theme.goldBorder
        border.width: 1
    }

    delegate: MenuItem {
        id: item

        height: 30
        padding: 6

        contentItem: Text {
            leftPadding: item.padding
            text: item.text
            elide: Text.ElideRight
            verticalAlignment: Text.AlignVCenter
            renderType: Text.NativeRendering
            font.family: Theme.fontFamily
            font.pixelSize: Theme.fontPx
            font.bold: true
            color: item.hovered ? Theme.goldDeep : "#61594d"
        }

        background: Rectangle {
            radius: 4
            color: item.hovered ? Theme.creamHoverTop : "transparent"
            border.color: item.hovered ? Theme.goldBorder : "transparent"
            border.width: 1
        }
    }
}
