import QtQuick
import ".."
import "../components"

// 占据任务详情位置的模板放大预览：棋盘格底 + 保持宽高比缩放
// （views/templates_panel.py 的 TemplateDetailView / _PreviewCanvas 的 QML 版）
Item {
    id: templateDetail

    Column {
        anchors.fill: parent
        anchors.margins: 32
        spacing: 6

        Item {
            width: parent.width
            height: 12
        }

        // 预览画布：透明区铺棋盘格，让 PNG 边界可辨认
        Item {
            id: previewHost
            width: parent.width
            height: parent.height - nameLabel.height - infoLabel.height
                    - bottomSpacer.height - 4 * 6

            Canvas {
                id: checker
                anchors.fill: parent
                // 透明区棋盘格（对照 _checker_tile：10px 方格，深浅藏青）
                readonly property int cell: 10

                onWidthChanged: checker.requestPaint()
                onHeightChanged: checker.requestPaint()
                onPaint: {
                    const ctx = getContext("2d")
                    ctx.reset()
                    ctx.fillStyle = Theme.checkerLight
                    ctx.fillRect(0, 0, width, height)
                    ctx.fillStyle = Theme.checkerDark
                    for (let y = 0; y < height; y += cell) {
                        for (let x = ((y / cell) % 2) * cell; x < width; x += 2 * cell) {
                            ctx.fillRect(x, y, cell, cell)
                        }
                    }
                }
            }

            Image {
                visible: App.templateSelected
                anchors.centerIn: parent
                width: parent.width
                height: parent.height
                source: App.templateSource
                fillMode: Image.PreserveAspectFit
                smooth: true
                mipmap: true
            }

            // 未选择模板时仅在预览区显示提示（对照 _show_empty）
            Column {
                visible: !App.templateSelected
                anchors.centerIn: parent
                spacing: 8

                OutlinedText {
                    anchors.horizontalCenter: parent.horizontalCenter
                    text: "未选择模板"
                    font.pixelSize: 14
                    font.weight: Font.Bold
                }
                OutlinedText {
                    anchors.horizontalCenter: parent.horizontalCenter
                    text: "在左侧模板库中点击一个模板查看大图"
                    font.pixelSize: Theme.headerPx
                }
            }
        }

        OutlinedText {
            id: nameLabel
            text: App.templateName
            font.pixelSize: 14
            font.weight: Font.Bold
        }

        OutlinedText {
            id: infoLabel
            text: App.templateInfo
            font.pixelSize: Theme.headerPx
        }

        Item {
            id: bottomSpacer
            width: 1
            height: 12
        }
    }
}
