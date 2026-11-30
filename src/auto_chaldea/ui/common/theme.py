# FGO 配色常量：QML 侧（app_controller / Theme.qml）与绘制核心共用。
# 旧 Widgets 版的 QSS / QPalette 逻辑已随 Widgets UI 移除。

FGO = {
    # -- 浅蓝基底 --
    "canvas": "#7ba9ba",  # 窗口画布兜底
    "surface": "#1a3049",  # 侧栏 / 活动栏 navy
    "overlay": "#23405c",  # 悬停高亮
    "selected": "#2c4160",  # 选中行 navy
    "border": "#0e1a28",
    "border_strong": "#8a744a",  # 哑金（空状态大图标）
    "text": "#e8e6df",  # 暖白（深底场景文字）
    "text_dark": "#16324a",  # 浅蓝底上的深藏青文字
    "muted": "#9aa7b5",  # 钢青灰
    "accent": "#d4b06a",  # 金 accent
    "accent_emphasis": "#b8935a",
    "brand": "#d4b06a",  # 活动栏选中指示条
    "success": "#5cbf6e",
    "success_emphasis": "#3f9e56",
    "success_hover": "#4aab5f",
    "danger": "#e0564e",
    "attention": "#d4a13f",  # 琥珀金
    "timeout": "#7fa8c9",  # 冷蓝（超时 = 停滞）
    # -- 奶油面板 / 金 --
    "text_on_cream": "#2c3a57",  # 白金底上的藏青文字
    "gold_text": "#eedb5a",  # 蓝底上的金色文字 / 图标
    "cream_top": "#f7f2e4",  # 列表卡片奶油渐变
    "cream_bottom": "#eee5cd",
    "cream_hover_top": "#fdfaf0",
    "cream_hover_bottom": "#f4ecd8",
    "cream_selected_top": "#fffdf4",
    "cream_selected_bottom": "#f6edd6",
    "gold": "#d4b06a",
    "gold_border": "#b89a5e",
    "gold_deep": "#8a6f3c",
    # -- 渐变端点（QPainter / QML 读这些键）--
    "run_top": "#e8c97e",  # 执行按钮金琥珀渐变
    "run_bottom": "#c99b3f",
    "stop_top": "#a63a3a",  # 停止按钮绯红渐变
    "stop_bottom": "#7c2430",
    "diamond_top": "#ffffff",  # 菱形底板白玉渐变（与胶囊按钮同款）
    "diamond_bottom": "#e3ddc8",
    "diamond_dim": "#6b7d90",  # 未选中灰版
    "pill_gold": "#dac254",  # 胶囊按钮 / 菱形金边
    "guide": "#4d647f",  # 树引导线（钢青，弱于 border_strong 的金）
}
