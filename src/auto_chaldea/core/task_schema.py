import re

DEFAULT_SCREEN_WIDTH = 1280
DEFAULT_SCREEN_HEIGHT = 720

REGION_ALIASES = {
    "左": (0, 0, DEFAULT_SCREEN_WIDTH // 2, DEFAULT_SCREEN_HEIGHT),
    "右": (DEFAULT_SCREEN_WIDTH // 2, 0, DEFAULT_SCREEN_WIDTH, DEFAULT_SCREEN_HEIGHT),
    "上": (0, 0, DEFAULT_SCREEN_WIDTH, DEFAULT_SCREEN_HEIGHT // 2),
    "下": (0, DEFAULT_SCREEN_HEIGHT // 2, DEFAULT_SCREEN_WIDTH, DEFAULT_SCREEN_HEIGHT),
    "左上": (0, 0, DEFAULT_SCREEN_WIDTH // 2, DEFAULT_SCREEN_HEIGHT // 2),
    "右上": (
        DEFAULT_SCREEN_WIDTH // 2,
        0,
        DEFAULT_SCREEN_WIDTH,
        DEFAULT_SCREEN_HEIGHT // 2,
    ),
    "左下": (
        0,
        DEFAULT_SCREEN_HEIGHT // 2,
        DEFAULT_SCREEN_WIDTH // 2,
        DEFAULT_SCREEN_HEIGHT,
    ),
    # 从者技能栏分区（由 flow 的 troop 字段按位次自动生成，yaml 不手写）。
    # 技能池图标全队通用，必须分区避免跨从者误命中。
    # 1280x720 基准，实测图标中心：74/162/250、392/480/568、709/797/885
    "1号位": (40, 480, 320, 720),
    "2号位": (330, 480, 620, 720),
    "3号位": (640, 480, 940, 720),
    # 宝具卡槽分区：发牌区里各从者位次的宝具卡固定位置（宝具卡不走普通指令
    # 卡槽位），由 flow 的 np 条目按从者位次自动限定，yaml 不手写。
    # 1280x720 基准，2026-12-03 实测（冠位戴冠战截图模板匹配验证）
    "1号宝具": (290, 70, 542, 350),
    "2号宝具": (542, 70, 758, 350),
    "3号宝具": (758, 70, 995, 350),
    # 立绘菜单分区：选目标画面里前排各从者位次的立绘行（立绘只有 3 个槽位），
    # 由 target 条目的 N号位 前缀自动限定（同名多副本消歧），yaml 不手写。
    # 1280x720 基准，待实测填写（填写前使用会报错提示）
    "1号目标": None,
    "2号目标": None,
    "3号目标": None,
    # 头像菜单分区：头像选择画面里的 6 个槽位（前排 1-3 + 后备 4-6），
    # 由 avatar 条目的 N号位 前缀自动限定（同名多副本消歧），yaml 不手写。
    # 1280x720 基准，待实测填写（填写前使用会报错提示）
    "1号头像": None,
    "2号头像": None,
    "3号头像": None,
    "4号头像": None,
    "5号头像": None,
    "6号头像": None,
    "右下": (
        DEFAULT_SCREEN_WIDTH // 2,
        DEFAULT_SCREEN_HEIGHT // 2,
        DEFAULT_SCREEN_WIDTH,
        DEFAULT_SCREEN_HEIGHT,
    ),
}


# 区域字段统一为坐标元组
def normalize_region(region):
    if region in (None, "", [], (), {}):
        return None

    if isinstance(region, str):
        region = region.strip()
        if not region:
            return None
        if region in REGION_ALIASES:
            coords = REGION_ALIASES[region]
            if coords is None:
                raise ValueError(
                    f"区域别名 {region!r} 的坐标尚未实测填写"
                    f"（task_schema.py 的 REGION_ALIASES，1280x720 基准）"
                )
            return coords
        values = [item.strip() for item in region.split(",")]
        if len(values) != 4:
            raise ValueError(f"Invalid region value: {region!r}")
        return tuple(int(value) for value in values)

    if isinstance(region, (list, tuple)) and len(region) == 4:
        return tuple(int(value) for value in region)

    return region


# 模板路径片段 → 表格友好名：技能/选卡/宝具步骤按 DSL 语义显示，
# 未识别的模板原样返回
def _label_part(part):
    key = part.strip()
    if not key:
        return key
    if key.startswith("技能池/skill_"):
        return f"技能{key[len('技能池/skill_') :]}"
    if key == "基本/御主技能":
        return "御主技能"
    match = re.fullmatch(r"(?i)master([1-3])", key)
    if match:
        return f"御主技能{match.group(1)}"
    if key.startswith("角色池/"):
        return key[len("角色池/") :]
    colors = {"基本/buster": "红", "基本/quick": "绿", "基本/arts": "蓝"}
    if key in colors:
        return colors[key]
    if key == "基本/attack":
        return "攻击"
    return key


# template 字段 → 表格友好名；multi 模式的逗号列表逐段翻译后以 "/" 连接。
# 候选凑齐红绿蓝三色即语义上的「任意卡都行」（multi 取最先命中的一张），
# 不再逐色罗列
_CARD_COLORS = {"红", "绿", "蓝"}


def _step_label(template):
    parts = [_label_part(part) for part in str(template).split(",") if part.strip()]
    if set(parts) == _CARD_COLORS:
        return "all"
    return "/".join(parts)


# 图任务（flow 展开后或手写 nodes）→ 表格显示行与节点行号映射。
# 返回 (rows, node_rows)：
#   rows — 显示行列表，与运行时步骤（展开命名坐标点后）一一对应，
#     模板列换成友好名；首尾固定加「准备」「收尾」锚点行，对应周回外壳
#   node_rows — {节点名: [该节点子步骤对应的表格行号]}，执行进度高亮用；
#     无子步骤的外壳节点由 flows 标记的 _phase（准备/收尾）落到锚点行
def task_step_view(task):
    if not isinstance(task, dict):
        return [], {}
    # 函数级导入避免模块循环（task_executor 依赖本模块的 normalize_region）
    from auto_chaldea.core.task_executor import expand_named_steps

    def anchor(name):
        return {"template": name, "region": "—", "mode": "—"}

    rows = [anchor("准备")]
    spans = {}
    offset = 1
    for name, node in (task.get("nodes") or {}).items():
        if not isinstance(node, dict):
            continue
        # 外壳节点（_phase: 准备/收尾）不占显示行：其子步骤（如苹果节点
        # 点苹果后的「决定」补体力）并入阶段锚点行，进度统一落在锚点上
        if node.get("_phase") is not None:
            continue
        node_spans = []
        for step in node.get("steps") or []:
            if not isinstance(step, dict) or not step.get("template"):
                continue
            for expanded in expand_named_steps([step]):
                # _merge_prev：本步骤与上一步共用同一显示行（如御主技能的
                # 菜单点击 + 坐标点击合并为「御主技能<N>」一行），执行进度
                # 的两个 position 都映射到该行
                if expanded.get("_merge_prev") and node_spans:
                    node_spans.append(node_spans[-1])
                    continue
                row = dict(expanded)
                # 技能条目展开时带 _label（角色/技能号），表格优先显示；
                # 其余按模板路径翻译友好名
                row["template"] = expanded.get("_label") or _step_label(
                    expanded.get("template")
                )
                rows.append(row)
                node_spans.append(offset)
                offset += 1
        if node_spans:
            spans[name] = node_spans
    rows.append(anchor("收尾"))

    node_rows = dict(spans)
    phase_rows = {"准备": 0, "收尾": len(rows) - 1}
    for name, node in (task.get("nodes") or {}).items():
        if not isinstance(node, dict):
            continue
        phase = node.get("_phase")
        if phase in phase_rows:
            node_rows[name] = [phase_rows[phase]]
    return rows, node_rows


# Center 是内部保留的位置常量（屏幕中心点击），yaml 中不允许编写：
# flow 任务不再生成，手写节点与子步骤中出现时加载即拒绝
def reject_center(task):
    if not isinstance(task, dict):
        return
    for name, node in (task.get("nodes") or {}).items():
        if not isinstance(node, dict):
            continue
        for field in ("template", "click"):
            if _contains_center(node.get(field)):
                raise ValueError(
                    f"node {name!r}: 'Center' is a reserved internal constant "
                    f"and cannot be written in yaml ({field} field)"
                )
        for step in node.get("steps") or []:
            if isinstance(step, dict) and _contains_center(step.get("template")):
                raise ValueError(
                    f"node {name!r}: 'Center' is a reserved internal constant "
                    f"and cannot be written in yaml (step template)"
                )


def _contains_center(value):
    if not isinstance(value, str):
        return False
    return any(part.strip().casefold() == "center" for part in value.split(","))
