# QML 版质感背景：QQuickPaintedItem 包装 widgets/textured_background.py
# 的既有 QPainter 几何（种子随机 random.Random(2026) 不移植 JS，
# JS 的 Math.random 不可播种）。阶段 7 删除 widgets 时此模块一并收编。

from PySide6.QtCore import QRectF
from PySide6.QtQuick import QQuickPaintedItem

from auto_chaldea.ui.widgets.textured_background import _build_layers, _paint_layers


class TexturedBackgroundItem(QQuickPaintedItem):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._bg_cache = None

    def paint(self, painter):
        # 注意：PySide6 的 QQuickItem.width/height 是方法而非属性
        width = round(self.width())
        height = round(self.height())
        if width <= 0 or height <= 0:
            return
        size = (width, height)
        if self._bg_cache is None or self._bg_cache[0] != size:
            self._bg_cache = (size, *_build_layers(*size))
        _paint_layers(
            painter,
            QRectF(0, 0, width, height),
            facets=self._bg_cache[1],
            streaks=self._bg_cache[2],
            grid=self._bg_cache[3],
        )


__all__ = ["TexturedBackgroundItem"]
