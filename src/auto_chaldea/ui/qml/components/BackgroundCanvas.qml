import QtQuick
import AutoChaldea 1.0

// FGO 质感背景容器：几何与种子随机由 Python 侧 TexturedBackground
// 绘制（QQuickPaintedItem 包装 widgets/textured_background.py）
Item {
    TexturedBackground {
        anchors.fill: parent
    }
}
