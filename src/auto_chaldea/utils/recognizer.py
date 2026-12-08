from pathlib import Path

import cv2
import numpy as np

from auto_chaldea.utils.paths import ADB_PATH, TEMPLATE_DIR
from auto_chaldea.utils.screen import get_screen

DEFAULT_TEMPLATE_SUFFIX = ".png"


# 读取模板图像，缺少后缀时默认使用 PNG。
# 带_alpha_通道的模板：alpha 即匹配掩码——0 的像素不参与相关系数与色差
# 计算，用于半透明 UI（底色随关卡背景变）只锚定不透明部分
def _load_template(template_dir, template_path):
    path = Path(str(template_path))
    if not path.suffix:
        path = path.with_suffix(DEFAULT_TEMPLATE_SUFFIX)
    template_file = template_dir / path
    try:
        image_data = np.fromfile(template_file, dtype=np.uint8)
    except OSError:
        return None, None
    raw = cv2.imdecode(image_data, cv2.IMREAD_UNCHANGED)
    if raw is None:
        return None, None
    if raw.ndim == 2:
        return cv2.cvtColor(raw, cv2.COLOR_GRAY2BGR), None
    if raw.shape[2] == 4:
        alpha = raw[:, :, 3]
        # 截图工具普遍存成 4 通道：全不透明的 alpha 不是掩码，走回
        # TM_CCOEFF_NORMED——CCORR 无均值减除，平坦亮区分数虚高会乱命中
        if (alpha < 255).any():
            return raw[:, :, :3], alpha
        return raw[:, :, :3], None
    return raw, None


# 在 frame 的 rect 区域 (x1, y1, x2, y2) 内做模板匹配，
# 返回带全屏坐标的匹配列表。
# 带掩码模板走 TM_CCORR_NORMED（OpenCV 仅 TM_SQDIFF / TM_CCORR_NORMED 支持
# 掩码）：无均值减除，全白画面等高亮场景的相关系数虚高，靠 max_color_diff 兜底
def _match_in_region(template, frame, rect, threshold, alpha=None):
    x1, y1, x2, y2 = rect
    search_area = frame[y1:y2, x1:x2]
    template_height, template_width = template.shape[:2]
    if search_area.shape[0] < template_height or search_area.shape[1] < template_width:
        return []

    if alpha is None:
        res_match = cv2.matchTemplate(search_area, template, cv2.TM_CCOEFF_NORMED)
    else:
        mask = cv2.merge([alpha] * 3).astype(np.float32) / 255.0
        res_match = cv2.matchTemplate(
            search_area, template, cv2.TM_CCORR_NORMED, mask=mask
        )
        res_match = np.nan_to_num(res_match, nan=0.0, posinf=0.0, neginf=0.0)
    return _extract_matches(
        res_match, template_width, template_height, x1, y1, threshold
    )


# 提取阈值以上且互不重叠的匹配结果（坐标已加回全屏偏移）
def _extract_matches(
    res_match, template_width, template_height, offset_x, offset_y, threshold
):
    matches = []
    while True:
        _, max_val, _, max_loc = cv2.minMaxLoc(res_match)
        if max_val < threshold:
            break

        left = offset_x + max_loc[0]
        top = offset_y + max_loc[1]
        matches.append(
            {
                "x": left + template_width // 2,
                "y": top + template_height // 2,
                "confidence": max_val,
                "left": left,
                "top": top,
                "width": template_width,
                "height": template_height,
            }
        )

        x1 = max(0, max_loc[0] - template_width // 2)
        y1 = max(0, max_loc[1] - template_height // 2)
        x2 = min(res_match.shape[1], max_loc[0] + template_width + template_width // 2)
        y2 = min(
            res_match.shape[0], max_loc[1] + template_height + template_height // 2
        )
        res_match[y1:y2, x1:x2] = 0.0

    return matches


# 匹配区域与模板的平均绝对色差（BGR 逐像素，0-255）：TM_CCOEFF_NORMED
# 归一化了亮度与对比度，"结构一致、仅灰度差异"的目标（如苹果用完后图标
# 压暗灰化）相关系数照样 0.999；HSV 饱和度又只对"去饱和"型灰化有效——
# 纯压暗的灰化饱和度近似不变。逐像素色差对两类灰化都敏感：可用目标与
# 模板出自同一渲染管线，色差接近 0；压暗 / 去饱和都会显著拉大色差
def _region_color_diff(frame, template, match, alpha=None):
    left, top = match["left"], match["top"]
    region = frame[top : top + match["height"], left : left + match["width"]]
    diff = cv2.absdiff(region, template)
    if alpha is not None:
        diff = diff[alpha > 0]
        if diff.size == 0:
            return 0.0
    return float(diff.mean())


# 剔除与模板色差超过 max_color_diff 的匹配：灰化目标相关系数分不开，靠
# 逐像素色差区分。命中与剔除都打印实测色差，供实机按日志校准阈值。
# 掩码模板的双职责：剔除全白画面等高亮场景下 TM_CCORR_NORMED 的虚高误报
def _filter_color_diff(matches, frame, template, max_color_diff, template_path, alpha=None):
    kept = []
    for match in matches:
        diff = _region_color_diff(frame, template, match, alpha)
        if diff > max_color_diff:
            print(
                f"[recognizer] drop {template_path} match at "
                f"({match['x']}, {match['y']}) confidence={match['confidence']:.3f}: "
                f"color_diff={diff:.1f} > max_color_diff={max_color_diff}"
            )
            continue
        print(
            f"[recognizer] keep {template_path} match at "
            f"({match['x']}, {match['y']}) confidence={match['confidence']:.3f}: "
            f"color_diff={diff:.1f} <= max_color_diff={max_color_diff}"
        )
        kept.append(match)
    return kept


# 只保留调用方需要的字段并按屏幕位置排序
def _compact_matches(matches):
    matches = [
        {"x": m["x"], "y": m["y"], "confidence": m["confidence"]} for m in matches
    ]
    matches.sort(key=lambda m: (m["y"], m["x"]))
    return matches


# 判断两个匹配区域是否重叠
def _rects_overlap(a, b):
    return (
        a["left"] < b["left"] + b["width"]
        and b["left"] < a["left"] + a["width"]
        and a["top"] < b["top"] + b["height"]
        and b["top"] < a["top"] + a["height"]
    )


# 区域裁剪到帧范围内，返回 (search_area, offset_x, offset_y)
def _crop_frame(frame, region):
    if region is None:
        return frame, 0, 0
    x1, y1, x2, y2 = region
    x1, y1 = max(0, int(x1)), max(0, int(y1))
    x2 = min(frame.shape[1], int(x2))
    y2 = min(frame.shape[0], int(y2))
    return frame[y1:y2, x1:x2], x1, y1


def find_all_matches(
    template_path,
    adb_path=ADB_PATH,
    template_dir=TEMPLATE_DIR,
    region=None,
    threshold=0.7,
    max_color_diff=None,
    device=None,
    screen=None,
):
    # 查找模板的全部匹配，并按屏幕位置排序。
    # 每次都在声明区域内全量搜索：同一模板在屏上可能有多个实例，
    # 且目标实例会随回合变化，缓存上次命中位置会锁死搜索范围
    # max_color_diff：匹配区域与模板的最大平均色差（0-255），可省略——
    # 用于过滤"结构一致、仅灰度差异"的灰化目标
    if screen is None:
        screen = get_screen(adb_path=adb_path, device=device)

    template, alpha = _load_template(template_dir, template_path)
    if template is None:
        return []

    frame = screen.capture()
    frame_width, frame_height = frame.shape[1], frame.shape[0]
    if region is None:
        region = (0, 0, frame_width, frame_height)

    matches = _match_in_region(template, frame, region, threshold, alpha)
    if max_color_diff is not None:
        matches = _filter_color_diff(
            matches, frame, template, float(max_color_diff), template_path, alpha
        )
    return _compact_matches(matches)


def find_all_matches_multi(
    template_paths,
    top_n=None,
    adb_path=ADB_PATH,
    template_dir=TEMPLATE_DIR,
    region=None,
    threshold=0.7,
    device=None,
    screen=None,
):
    # 在同一帧截图中匹配多个模板并返回前 N 个结果
    if isinstance(template_paths, str):
        template_paths = [template_paths]

    if screen is None:
        screen = get_screen(adb_path=adb_path, device=device)

    frame = screen.capture()
    search_area, offset_x, offset_y = _crop_frame(frame, region)

    candidates = []
    frame_height, frame_width = frame.shape[:2]
    for template_path in template_paths:
        template, alpha = _load_template(template_dir, template_path)
        if template is None:
            continue

        matches = _match_in_region(
            template,
            frame,
            (
                offset_x,
                offset_y,
                min(frame_width, offset_x + search_area.shape[1]),
                min(frame_height, offset_y + search_area.shape[0]),
            ),
            threshold,
            alpha,
        )
        for match in matches:
            match["template"] = str(template_path)
            candidates.append(match)

    # 重叠时保留置信度更高的结果。
    candidates.sort(key=lambda m: m["confidence"], reverse=True)
    accepted = []
    for candidate in candidates:
        if any(_rects_overlap(candidate, kept) for kept in accepted):
            continue
        accepted.append(candidate)

    accepted.sort(key=lambda m: (m["y"], m["x"]))
    if top_n is not None:
        accepted = accepted[:top_n]

    return [
        {
            "x": m["x"],
            "y": m["y"],
            "confidence": m["confidence"],
            "template": m["template"],
        }
        for m in accepted
    ]


def find_best_match(
    template_path,
    adb_path=ADB_PATH,
    template_dir=TEMPLATE_DIR,
    region=None,
    threshold=0.8,
    device=None,
    screen=None,
):
    # 返回超过阈值的最高置信度结果
    if screen is None:
        screen = get_screen(adb_path=adb_path, device=device)

    template, alpha = _load_template(template_dir, template_path)
    if template is None:
        return None

    frame = screen.capture()
    search_area, offset_x, offset_y = _crop_frame(frame, region)

    matches = _match_in_region(
        template,
        frame,
        (
            offset_x,
            offset_y,
            offset_x + search_area.shape[1],
            offset_y + search_area.shape[0],
        ),
        threshold,
        alpha,
    )
    if not matches:
        return None

    best = max(matches, key=lambda m: m["confidence"])
    return {"x": best["x"], "y": best["y"], "confidence": best["confidence"]}
