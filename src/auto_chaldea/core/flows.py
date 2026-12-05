# 内置标准流程图：把周回外壳（助战 → 开始 → 战斗 → 结算）沉淀为
# 代码内置的图模板，任务文件只写每回合脚本。DSL 规则见 docs/task-yaml.md「标准周回 flow」

import re

from auto_chaldea.core import servants

FLOW_STANDARD_FARM = "标准周回"

# 结算链与战斗节点的公共模板路径
_T_TOUCH = "基本/请点击游戏界面"
_T_NEXT = "基本/下一步"
_T_ATTACK = "基本/attack"
_T_MASTER = "基本/御主技能"
_T_CONTINUOUS = "基本/连续出击"
_T_SILVER_APPLE = "基本/银苹果"
_T_GOLD_APPLE = "基本/金苹果"
_T_CONFIRM = "基本/决定"
# 苹果点击节点的最大平均色差（BGR 逐像素，0-255）：苹果用完后图标灰化，
# 结构与可用时一致，而模板相关系数归一化了亮度对比度，灰化后照样 0.99+，
# threshold 分不开；HSV 饱和度又只对"去饱和"型灰化有效（纯压暗的灰化
# 饱和度近似不变）。改用匹配区域与模板的逐像素色差：可用态与模板出自
# 同一渲染管线，色差接近 0；灰化显著拉大色差。实机首次运行看
# [recognizer] keep/drop 日志里的实测 color_diff：若可用苹果被误过滤
# （keep 里的色差偏高）或灰化苹果漏过滤（drop 前的点击显示色差偏低），
# 微调这两个值
_SILVER_APPLE_MAX_COLOR_DIFF = 15.0
_GOLD_APPLE_MAX_COLOR_DIFF = 15.0
# 选卡槽位间的点击间隔（秒）：选中动画较短，压到 0.3 加快选卡节奏
_CARD_STEP_INTERVAL = 0.3

# 选目标条目补第二击加速动画的延迟（秒）：第一击选中目标、动画开始后，
# 第二击落在动画播放中加速播放（内部延后双击，无需手写 Center 点击）
TARGET_DOUBLE_DELAY = 0.5


# 内置 flow → 构建函数；type: flow 时取用，返回 {"entry": [...], "nodes": {...}}
_FLOWS = {}


# 展开 flow 任务为图任务：type 为 'flow' 时用内置图模板构建节点图；
# type 为 'nodes' 或缺省时原样返回（手写 nodes 的逃生门）。
# 展开结果去掉 type 键保证幂等：任务在 loader 处展开一次，下游（UI、
# execute_graph）重复进入展开只是无害的空操作
def expand_flow(task):
    if not isinstance(task, dict) or not task.get("type"):
        return task
    kind = str(task["type"]).strip()
    if kind == "nodes":
        return task
    if kind != "flow":
        raise ValueError(f"Unknown type: {kind!r}, expected 'flow' or 'nodes'")
    if task.get("nodes"):
        # 手写节点优先：两者同时存在时以 nodes 为准
        print("[flow] task defines both 'type: flow' and 'nodes'; using 'nodes'")
        return task
    built = _FLOWS[FLOW_STANDARD_FARM](task)
    expanded = {key: value for key, value in task.items() if key != "type"}
    expanded.update({"entry": built["entry"], "nodes": built["nodes"]})
    return expanded


# ---- 标准周回 ----


def _build_standard_farm(task):
    turn_map = task.get("turns")
    if not isinstance(turn_map, dict) or not turn_map:
        raise ValueError(
            f"Flow {FLOW_STANDARD_FARM!r} requires a non-empty 'turns' mapping"
        )
    try:
        turns = sorted(int(turn) for turn in turn_map)
    except (TypeError, ValueError) as error:
        raise ValueError(f"'turns' keys must be turn numbers: {turn_map!r}") from error
    if turns != list(range(1, len(turns) + 1)):
        raise ValueError(
            f"'turns' keys must be consecutive turns starting at 1: {turns}"
        )
    # troop：三个位次的从者名（名字或昵称），决定技能栏分区。技能池图标
    # 全队通用，skill 条目必须按位次分区，否则共享图标会跨从者误命中
    troop = servants.resolve_troop(task.get("troop"))

    # 连刷次数由 UI 的执行次数输入驱动，存于共享状态仓（remaining = 尚未
    # 开始的轮数）。一次循环的边界：起始 = 选助战命中；结束 = 命中连续出击
    # （store_cost 消耗一次并回到选助战开启下一轮）或结算画面点完后命中
    # 「任务完成」（回到自由关卡地图）/「任务完成选关」（主线/幕间回到
    # 任务列表画面）终点线，结束本次图执行。worker 侧 while remaining > 0
    # 决定是否继续下一轮，因此一轮图执行可覆盖多轮周回。
    # 苹果策略同样由状态仓驱动，是会话级开关（store_gate 纯门控，命中不
    # 消耗）：use_apples=1 时苹果点击节点生效（体力不足弹窗点苹果 + 决定
    # 补体力继续），同一会话内每次弹窗都能命中；no_apples=1（不允许用苹果）
    # 时只识别弹窗即经 end_reason 正常收束，worker 回退本次消耗的轮数并
    # 上报实际完成轮数。两个键由 UI 在开始执行时写入，互斥
    nodes = {
        "选助战": {
            "template": "助战池/选助战",
            "region": "右",
            "next": ["开始任务"],
            # 周回外壳节点标记：无子步骤，执行进度落在「准备」锚点行
            "_phase": "准备",
        },
        "开始任务": {
            "template": "基本/开始任务",
            "region": "右下",
            "timeout": 3,
            "next": [_battle_node(1), *_apple_nodes()],
            "_phase": "准备",
        },
    }
    # 换人状态：御主技能3 + avatar 两名（先换下、后换入）推断换入从者
    # 占用的前排槽位，跨回合持续（换上后一直前排）。裸引用后备从者时
    # 自动使用换入槽位分区，无需手写 N号位 前缀
    swaps = {}
    for position, turn in enumerate(turns):
        battle = _battle_node(position + 1)
        if position + 1 < len(turns):
            next_candidates = [_battle_node(position + 2), "结算点屏"]
        else:
            next_candidates = ["结算点屏"]
        nodes[battle] = {
            "template": _T_ATTACK,
            "region": "右下",
            "action": "none",
            "steps": _battle_steps(turn_map[turn], troop, swaps),
            "next": next_candidates,
        }
    nodes.update(
        {
            # 结算链 = 点屏 ⇄ 下一步 双节点互相/自环循环（下一步界面可能
            # 连续出现多个，如活动点数报酬），链尾不放选助战——它不会出现
            # 在结算画面里，只作为下一循环的入口由连续出击或 worker 路由。
            # 收束走正向终点线：连续出击（仍有剩余轮数）、任务完成（回到
            # 自由关卡地图，开始任务按钮重新出现）或任务完成选关（主线/
            # 幕间打完回到任务列表画面，左上角出现关闭按钮）= 全部轮次
            # 打完。不再用"无候选命中的静默宽限期"猜收尾——终点线不出现
            # 就一直等，绊抽奖动画再慢也不会让图提前收束（挂死风险由任务
            # 级超时兜底，尚未实现）
            "结算点屏": {
                "template": _T_TOUCH,
                "region": "下",
                # 盲点推进限次（MaaFgo max_hit 150 同款纪律）：exec_times 是
                # pass 级、跨连续出击多轮累计，轮次边界由连续出击的
                # reset_exec 重置；单轮内超限说明画面失控，停止盲点改等
                # 下一步/连续出击/终点线（响亮失败靠任务级超时兜底）
                "max_times": 50,
                "next": [
                    "任务完成",
                    "任务完成选关",
                    "结算点屏",
                    "结算下一步",
                    "连续出击",
                ],
                # 周回外壳节点标记：无子步骤，执行进度落在「收尾」锚点行
                "_phase": "收尾",
            },
            "结算下一步": {
                "template": _T_NEXT,
                "region": "右下",
                "next": [
                    "任务完成",
                    "任务完成选关",
                    "结算点屏",
                    "结算下一步",
                    "连续出击",
                ],
                "_phase": "收尾",
            },
            # 连续出击：始终留在终点线候选集里判断，剩余轮数决定点还是不点。
            # 还有剩余（remaining ≥ 1）→ 点击 = 开启下一循环，随后尝试匹配
            # 选助战开始新一轮；次数耗尽（remaining = 0）→ 不点，按终点线
            # 锚点观察（这一屏本身 = 奖励全部点完的正向证据），持续命中
            # stable_seconds 即收束本次图执行。点击后游戏判断体力：够 →
            # 直接进选助战；不够 → 弹出苹果选择窗，由苹果节点接管
            "连续出击": {
                "template": _T_CONTINUOUS,
                "store_cost": "remaining",
                "stable_seconds": 3,
                # 轮次边界：点击 = 开启下一轮，重置轮内限次节点的执行计数
                "reset_exec": ["结算点屏"],
                "next": ["选助战", *_apple_nodes()],
                "_phase": "收尾",
            },
            # 任务完成（终点线锚点）：最后一轮结算点完后回到任务选择画面，
            # 开始任务按钮重新出现 = 全部轮次收束。只识别不点击，持续命中
            # stable_seconds 秒才收束（防转场动画单帧闪现，MaaFgo 同款防
            # 抖）；观察期间画面离开锚点即重置计时
            "任务完成": {
                "template": "基本/开始任务",
                "region": "右下",
                "action": "none",
                "stable_seconds": 3,
                "next": [],
                "_phase": "收尾",
            },
            # 任务完成选关（终点线锚点）：主线/幕间等剧情关卡打完不回自由
            # 关卡地图，而是回到任务列表画面（左上角关闭按钮）——自由关卡
            # 的「任务完成」锚点（开始任务按钮）在这类画面不出现，缺了它
            # 图会一直等下去。与任务完成同款防抖纪律，只识别不点击
            "任务完成选关": {
                "template": "基本/关闭",
                "region": "左上",
                "action": "none",
                "stable_seconds": 3,
                "next": [],
                "_phase": "收尾",
            },
            **_apple_node_map(),
        }
    )
    return {"entry": ["选助战"], "nodes": nodes}


# 苹果相关节点的候选列表：银苹果在金苹果之前 = 优先银色；苹果耗尽排在
# 银/金之后兜底，只有两个点击节点都没命中（苹果全部灰化用完）才轮到它
def _apple_nodes():
    return ["银苹果", "金苹果", "苹果耗尽", "体力不足银", "体力不足金"]


# 苹果节点定义：允许苹果（use_apples）→ 识别到弹窗点苹果（节点 action
# 默认点击）后子步骤点决定补体力，回选助战继续本轮，max_color_diff 过滤
# 掉灰化的已用完苹果（相关系数分不开，靠逐像素色差）；银/金都灰化时苹果
# 耗尽节点兜底收束（它不做色差过滤——灰化的银苹果照样命中，能到这一步
# 说明前面的点击节点都没命中）；不允许（no_apples）→ 只识别弹窗不点击，
# 经 end_reason 正常收束本次图执行。store_gate 是会话级纯开关（命中不
# 消耗）：同一会话内每次体力不足弹窗都能再次命中，不会像消耗键那样用
# 一次就失效
def _apple_node_map():
    confirm_steps = [{"template": _T_CONFIRM}]
    return {
        "银苹果": {
            "template": _T_SILVER_APPLE,
            "max_color_diff": _SILVER_APPLE_MAX_COLOR_DIFF,
            "store_gate": "use_apples",
            "steps": confirm_steps,
            "next": ["选助战"],
            "_phase": "收尾",
        },
        "金苹果": {
            "template": _T_GOLD_APPLE,
            "max_color_diff": _GOLD_APPLE_MAX_COLOR_DIFF,
            "store_gate": "use_apples",
            "steps": confirm_steps,
            "next": ["选助战"],
            "_phase": "收尾",
        },
        "苹果耗尽": {
            "template": _T_SILVER_APPLE,
            "action": "none",
            "store_gate": "use_apples",
            "end_reason": "苹果耗尽",
            "_phase": "收尾",
        },
        "体力不足银": {
            "template": _T_SILVER_APPLE,
            "action": "none",
            "store_gate": "no_apples",
            "end_reason": "体力不足",
            "_phase": "收尾",
        },
        "体力不足金": {
            "template": _T_GOLD_APPLE,
            "action": "none",
            "store_gate": "no_apples",
            "end_reason": "体力不足",
            "_phase": "收尾",
        },
    }


def _battle_node(position):
    return f"战斗{position}"


# 全角逗号与半角逗号一致视为分隔符（中文输入习惯）：np: [A，B] 会被 YAML
# 解析成含一个字符串的列表（全角逗号不是 YAML 分隔符），这里再拆开成
# 多个候选名，避免拼出带全角逗号的垃圾模板名
def _split_names(value):
    return [part.strip() for part in re.split(r"[,，]", str(value)) if part.strip()]


# 回合脚本条目 → 节点子步骤列表（复用 task_executor 的步骤语法）。
# troop：归一化名/昵称 → 位次列表，skill 条目按位次生成技能栏分区。
# swaps：换人状态（换入从者 → 换入槽位），由御主技能3换人声明与 dead 离场
# 声明推断、跨回合共享
def _battle_steps(battle, troop, swaps=None):
    if not isinstance(battle, dict):
        raise ValueError(f"Battle entry must be a mapping, got {battle!r}")
    if battle.get("attack") is not None:
        # 攻击按钮点击已内置到 cards：解析到选卡自动先点右下攻击
        raise ValueError(
            f"'attack' is built into 'cards' now; remove the field: {battle!r}"
        )
    if battle.get("count") is not None:
        # 每个选卡槽位就是一次识别点击，不再需要 count
        raise ValueError(
            f"'count' is no longer used; each cards entry is one pick: {battle!r}"
        )
    skills = battle.get("skills") or []
    steps = []
    for skill in skills:
        steps.extend(_skill_steps(skill, troop, swaps))

    cards = battle.get("cards")
    if cards:
        # 裸字符串 → 单槽位简写（如 cards: all），与列表等价
        if isinstance(cards, str):
            cards = [cards]
        if not isinstance(cards, list) or not cards:
            raise ValueError(f"'cards' must be a non-empty list: {cards!r}")
        if len(cards) > 3:
            raise ValueError(
                f"a FGO turn selects at most 3 cards (NP included), got {len(cards)}: {cards!r}"
            )
        # 攻击按钮固定在屏幕右下：解析到选卡即自动先点攻击，无需显式配置；
        # 个别界面差异用 attack_region 覆盖
        attack_step = {"template": _T_ATTACK, "region": "右下"}
        if battle.get("attack_region"):
            attack_step["region"] = battle["attack_region"]
        steps.append(attack_step)

        # cards = 选卡槽位序列，每个槽位一次识别点击：
        #   字符串 → 单一目标；数组 → 目标范围（multi 取最靠前的一个命中）；
        #   {np: 名} → 宝具。已选中的卡会出现选中标记，置信度下降不再命中，
        #   因此相邻槽位的候选范围可以安全重叠。槽位间隔压到 0.3 秒
        #   （默认 1.0）；攻击按钮不在此列，点击后保留完整间隔等发牌动画
        for entry in cards:
            if isinstance(entry, dict) and entry.get("np"):
                # 宝具：np 值为字符串或列表（候选范围，任一命中）。各项优先按
                # 角色引用走档案（宝具模板列表，强化改名并列任一命中），不是
                # 已登记角色时按原始模板名处理；宝具点击后紧接选卡，无需中央点击。
                # 名字可带 N号位 前缀指定副本：宝具卡槽按从者位次固定，识别
                # 区域自动限定为该位次的宝具卡槽分区（同名多副本宝具卡面相同，
                # 模板区分不了位次，靠分区区分）
                refs = entry["np"]
                if isinstance(refs, str):
                    refs = [refs]
                if (
                    not isinstance(refs, list)
                    or not refs
                    or not all(isinstance(ref, str) and ref.strip() for ref in refs)
                ):
                    raise ValueError(
                        f"cards 'np' must be a name or a list of names: {refs!r}"
                    )
                names = [piece for ref in refs for piece in _split_names(ref)]
                templates = []
                zone = None
                for name in names:
                    ref, position = _split_position_prefix(name)
                    resolved = servants.resolve_np(ref)
                    if resolved is None:
                        # 宝具卡面按角色目录归档，裸宝具名定位不了文件，
                        # 未登记角色直接报错而不是拼原始模板路径
                        raise ValueError(
                            f"np 引用 {name!r}：{ref!r} 不是已登记角色，"
                            f"请先用 scripts/servant.py 建档案并登记宝具模板"
                        )
                    templates.extend(resolved)
                    resolved_zone = _np_zone(ref, position, troop, name, swaps)
                    if resolved_zone is not None:
                        if zone is not None and zone != resolved_zone:
                            raise ValueError(
                                f"np {refs!r}：候选 {name!r} 的宝具卡槽分区为 "
                                f"{resolved_zone}号宝具，与 {zone}号宝具 不一致，"
                                f"请拆成多个 np 条目"
                            )
                        zone = resolved_zone
                # 逐项解析可能重复（角色 + 模板名混写），保序去重
                templates = list(dict.fromkeys(templates))
                # 表格直接显示宝具名，维护者一眼看出是哪张宝具；
                # 多候选（强化改名/多角色）显示成 [名1, 名2] 列表
                np_names = [part.strip().rsplit("/", 1)[-1] for part in templates]
                np_label = (
                    np_names[0]
                    if len(np_names) == 1
                    else "[" + ", ".join(np_names) + "]"
                )
                np_step = {
                    "template": ",".join(templates),
                    "_label": np_label,
                    "step_interval": _CARD_STEP_INTERVAL,
                }
                if zone is not None:
                    np_step["region"] = f"{zone}号宝具"
                if len(templates) > 1:
                    np_step["mode"] = "multi"
                    np_step["count"] = 1
                steps.append(np_step)
                continue
            names = [entry] if isinstance(entry, str) else entry
            if (
                not isinstance(names, list)
                or not names
                or not all(isinstance(name, str) and name.strip() for name in names)
            ):
                raise ValueError(
                    f"cards entry must be a card name, a list of names, "
                    f"or a mapping with 'np': {entry!r}"
                )
            pieces = [piece for name in names for piece in _split_names(name)]
            # all → 红绿蓝三色并列任一命中，等价于 [buster, arts, quick] 的简写
            names = []
            for piece in pieces:
                if piece.strip().lower() == "all":
                    names.extend(("buster", "arts", "quick"))
                else:
                    names.append(piece)
            templates = ",".join(f"基本/{name}" for name in names)
            if len(names) == 1:
                steps.append(
                    {"template": templates, "step_interval": _CARD_STEP_INTERVAL}
                )
            else:
                steps.append(
                    {
                        "template": templates,
                        "mode": "multi",
                        "count": 1,
                        "step_interval": _CARD_STEP_INTERVAL,
                    }
                )
    return steps


# 技能条目 → 子步骤列表：本体点击 + 可选 target / avatar 子步骤（选目标 + 延后双击）。
# 技能条目只支持 skill / master / const；target / avatar 不是独立条目，
# 而是挂在条目上的子步骤字段（target 匹配立绘，avatar 匹配头像，二选一）。
# 动画加速内化为双击 / 延后双击，不再生成显式的 Center 点击步骤。
# troop：归一化名/昵称 → 位次列表。skill 条目的识别区域自动限定为该从者
# 位次的技能栏分区（技能池图标全队通用，不分区会跨从者误命中）；
# 同名多副本（自出 + 助战）用 "N号位名字/技能号" 前缀消歧。
# swaps：御主技能3换人（_infer_swap）/ dead 离场声明（_infer_dead）推断的
# 换入槽位，跨回合共享
def _skill_steps(skill, troop, swaps=None):
    if not isinstance(skill, dict):
        raise ValueError(f"Skill entry must be a mapping, got {skill!r}")
    if skill.get("center") is not None:
        raise ValueError(
            f"'center' field is removed; animation acceleration is applied "
            f"automatically (double / delayed double): {skill!r}"
        )
    # 位次分区替代手写定位：index 随匹配数漂移（灰色图标、其他从者的同款
    # 图标都会改变匹配列表），手填 region 坐标易错且每个任务重复
    for field in ("index", "region"):
        if skill.get(field) is not None:
            raise ValueError(
                f"skill 条目不再支持 {field!r}：troop 声明位次后按从者自动限定"
                f"技能栏分区；同名多副本用 N号位 前缀消歧（如 1号位所长/2）: {skill!r}"
            )

    # dead：离场声明条目——击坠 / 献祭 / 即死技巧等"前排离场、后备顶上"
    # 的机制统一声明（不点击、不生成子步骤，只更新换人状态），见 _declare_dead
    if skill.get("dead") is not None:
        _declare_dead(skill, troop, swaps if swaps is not None else {})
        return []

    # const：常量基础步骤——无识别的固定点击（命名坐标点等），原样透传，
    # 不参与动画加速分派
    if skill.get("const") is not None:
        value = skill["const"]
        if not isinstance(value, str) or not value.strip():
            raise ValueError(
                f"Skill entry 'const' must be a non-empty value: {skill!r}"
            )
        if value.strip().casefold() == "center":
            raise ValueError(
                f"'Center' is a reserved internal constant and cannot be "
                f"written in yaml: {skill!r}"
            )
        return [{"template": value.strip()}]

    step = {}
    master_number = None
    if skill.get("pool") is not None:
        raise ValueError(
            f"'pool' is removed; write the skill as 角色/技能号 via 'skill' "
            f"(character records live in data/servants/): {skill!r}"
        )
    if skill.get("skill") is not None:
        # 角色引用 → 技能池模板（角色档案解析，见 servants）；多图标变体并列
        # 时任一命中，与 target 列表语义一致。名字可带 N号位 前缀指定副本
        ref, position = _split_position_prefix(str(skill["skill"]))
        resolved = servants.resolve_skill(ref)
        # 后备从者在换人声明（御主技能3）之后裸引用即用换入槽位分区；
        # 无声明时才需要换入槽位前缀（如 3号位姑姑）
        zone = _troop_zone(
            resolved["servant"],
            position,
            troop,
            skill["skill"],
            post_swap=True,
            swaps=swaps,
        )
        if len(resolved["templates"]) == 1:
            step["template"] = resolved["templates"][0]
        else:
            step["template"] = ",".join(resolved["templates"])
            step["mode"] = "multi"
            step["count"] = 1
        step["_label"] = resolved["label"]
        # 识别区域 = 该从者位次的技能栏分区（区域别名见 task_schema）
        step["region"] = f"{zone}号位"
    elif skill.get("master") is not None:
        master_number = _master_number(skill)
        step["template"] = _T_MASTER
        # 御主技能图标固定在右侧：单击打开御主菜单。
        # 表格只显示「御主技能<N>」一行：菜单点击与坐标点击共用一行，
        # 后续 Master<N> 步骤以 _merge_prev 并入
        step["_label"] = f"御主技能{master_number}"
        step.setdefault("region", "右")
    else:
        raise ValueError(
            f"Skill entry needs 'pool', 'master' or 'const' "
            f"(target is a sub-step field on the entry): {skill!r}"
        )

    steps = [step]
    body = step
    if master_number is not None:
        # 技能本体在御主菜单里位置固定：Master<N> 命名坐标点直接点击，
        # 不走模板识别
        body = {"template": f"Master{master_number}", "_merge_prev": True}
        steps.append(body)

    target = skill.get("target")
    avatar = skill.get("avatar")
    if target and avatar:
        raise ValueError(
            f"Skill entry 'target' and 'avatar' are mutually exclusive "
            f"(target matches portraits, avatar matches icons): {skill!r}"
        )
    # target 扫角色池全部立绘，avatar 扫全部头像（avatar*.png，与立绘按余部
    # 一一配对），用于目标画面只出现头像图标、立绘匹配不到的场景。
    # 名字可带 N号位 前缀：同名多副本（自出 + 助战）的立绘/头像相同，
    # 按位次限定菜单槽位分区消歧（立绘 3 槽位、头像 6 槽位）
    field, value = ("target", target) if target else ("avatar", avatar)
    if value:
        # 支持单个名字或名字列表。列表语义按字段分派：
        #   target 列表 = multi 任一命中（一个选目标步骤，取屏幕最靠前的
        #     一个命中，可兼容不同灵基立绘）——立绘选目标只点一次；
        #   avatar 列表 = 顺序点击（换人是两步：先选换下的从者、再选换入的
        #     从者），每个名字一个子步骤按序执行，号位前缀按名字各自生效
        if isinstance(value, str):
            names = [value.strip()]
        elif isinstance(value, list):
            names = [name.strip() if isinstance(name, str) else "" for name in value]
        else:
            names = []
        if not names or not all(names):
            raise ValueError(
                f"Skill entry '{field}' must be a non-empty name or a list "
                f"of names: {skill!r}"
            )
        # 目标名优先走角色档案解析（角色 → 角色池目录全部立绘/头像），
        # 不是已登记角色时按原始模板路径处理。
        # 表格不单独渲染目标行：并入技能行，标签追加 ->目标名
        # （avatar 带头像: 前缀，与 target 行区分）
        sequential = field == "avatar" and len(names) > 1
        resolver = (
            servants.resolve_target if field == "target" else servants.resolve_avatar
        )
        entries = []
        zone = None
        for name in names:
            ref, position = _split_position_prefix(name)
            templates = resolver(ref)
            servant = None
            entry_zone = None
            if templates is None:
                if position is not None:
                    raise ValueError(
                        f"Skill entry '{field}' {name!r}: N号位 前缀需要已登记角色，"
                        f"{ref!r} 不是已登记角色（将按原始模板路径处理）"
                    )
                templates = [f"角色池/{ref}"]
            else:
                servant = servants.load_servants().resolve(ref)
                if position is not None:
                    entry_zone = _troop_zone(
                        servant.name,
                        position,
                        troop,
                        name,
                        context=f"{field} 引用",
                        max_zone=6 if field == "avatar" else 3,
                        swaps=swaps,
                    )
                    # 顺序点击各步各自分区；单一步骤时多个前缀必须一致
                    # （一个选目标步骤只能限定一个菜单槽位分区）
                    if not sequential:
                        if zone is not None and entry_zone != zone:
                            raise ValueError(
                                f"Skill entry '{field}' {names!r}: 各目标的 N号位 "
                                f"前缀不一致（{zone} / {entry_zone}），一个选目标"
                                f"步骤只能限定一个菜单槽位分区"
                            )
                        zone = entry_zone
            entries.append(
                {
                    "templates": templates,
                    "zone": entry_zone,
                    "servant": servant,
                    "position": position,
                }
            )
        # 御主技能3 + 两名头像 = 换人声明：先选换下的从者、再选换入的从者。
        # 据此推断换入从者占用的前排槽位并记入 swaps，之后的 skill / np
        # 裸引用自动使用换入槽位分区，无需手写 N号位 前缀
        if swaps is not None and master_number == 3 and len(entries) == 2:
            _infer_swap(entries, troop, swaps)
        prefix = "" if field == "target" else "头像:"
        if sequential:
            target_label = "->" + prefix + "→".join(names)
        elif len(names) == 1:
            target_label = f"->{prefix}{names[0]}"
        else:
            target_label = "->[" + ", ".join(prefix + name for name in names) + "]"
        # 标签挂在合并行的首步上：skill 行是本体，master 行在菜单点击步
        if "_label" in step:
            step["_label"] += target_label
        else:
            step["_label"] = target_label.lstrip(">")
        if sequential:
            # 顺序点击：中间步只单击推进菜单
            for entry in entries[:-1]:
                avatar_step = {"template": ",".join(entry["templates"])}
                if len(entry["templates"]) > 1:
                    avatar_step["mode"] = "multi"
                    avatar_step["count"] = 1
                if entry["zone"] is not None:
                    avatar_step["region"] = f"{entry['zone']}号头像"
                steps.append({**avatar_step, "_merge_prev": True})
            entry = entries[-1]
            avatar_step = {
                "template": ",".join(entry["templates"]),
                "_merge_prev": True,
            }
            if len(entry["templates"]) > 1:
                avatar_step["mode"] = "multi"
                avatar_step["count"] = 1
            if entry["zone"] is not None:
                avatar_step["region"] = f"{entry['zone']}号头像"
            steps.append(avatar_step)
            if master_number == 3 and len(entries) == 2:
                # 御主技能3换人：选完两人后须点「进行更替」按钮才执行换人；
                # 末步不双击（此时画面静止等待确认），延后双击挂在确认步上
                # ——点击后动画开始，第二击加速播放
                steps.append(
                    {
                        "template": "基本/进行更替",
                        "double": TARGET_DOUBLE_DELAY,
                        "_merge_prev": True,
                    }
                )
            return steps
        parts = [t for entry in entries for t in entry["templates"]]
        target_step = {
            "template": ",".join(parts),
            "double": TARGET_DOUBLE_DELAY,
            "_merge_prev": True,
        }
        if len(parts) > 1:
            target_step["mode"] = "multi"
            target_step["count"] = 1
        if zone is not None:
            # N号位 前缀：识别区域限定为该位次的菜单槽位分区（立绘 1-3 号目标 /
            # 头像 1-6 号头像，区域别名见 task_schema，yaml 不手写）
            target_step["region"] = (
                f"{zone}号目标" if field == "target" else f"{zone}号头像"
            )
        steps.append(target_step)
    else:
        # 无 target / avatar：双击本体——第一击触发技能，第二击加速动画播放
        body["double"] = True
    return steps


# 引用的名字段剥出位次前缀："1号位所长/2" → ("所长/2", 1)。
# 前缀可省略；位次合法性由 _troop_zone 对照 troop 校验（1-6：1-3 前排、
# 4-6 后备，各引用字段再按菜单槽位数收窄）
def _split_position_prefix(ref):
    parts = [part.strip() for part in ref.split("/")]
    match = re.fullmatch(r"([1-6])号位(.+)", parts[0])
    if match:
        parts[0] = match.group(2).strip()
        return "/".join(parts), int(match.group(1))
    return "/".join(parts), None


# 御主技能3 + avatar 两名 → 推断换入从者占用的前排槽位，记入 swaps。
# avatar 点击顺序 = 先换下、后换入：换下者须占前排（1-3）、换入者须为
# 后备（位次全部 > 3），换入后占据换下者的槽位。推断不了（名字未登记、
# 位次不符、换下者同名多副本）就静默跳过——换人声明只是信息来源，
# 后续引用的合法性仍由 _troop_zone / _np_zone 校验兜底
def _infer_swap(entries, troop, swaps):
    out, incoming = entries[0], entries[1]
    if out.get("servant") is None or incoming.get("servant") is None:
        return
    out_positions = troop.get(servants.normalize_name(out["servant"].name)) or []
    in_positions = troop.get(servants.normalize_name(incoming["servant"].name)) or []
    if not out_positions or not in_positions:
        return
    if all(pos > 3 for pos in out_positions) or not all(
        pos > 3 for pos in in_positions
    ):
        return
    if out.get("position") is not None:
        slot = out["position"]
    else:
        front = [pos for pos in out_positions if pos <= 3]
        if len(front) != 1:
            return
        slot = front[0]
    # 按该从者全部键（本名 + 昵称）记录：引用处可能写昵称（姑姑）也可能
    # 解析成规范名（喀耳刻），两个路径的查找键不同
    for key in incoming["servant"]:
        swaps[servants.normalize_name(key)] = slot


# dead 离场声明条目 → 推断后备顶替并记入 swaps。击坠 / 献祭 / 即死技巧等
# "前排离场、后备顶上"的机制统一归结为同一事实：前排某人离场，后备顶替
# 进入离场者原槽位（FGO 队伍槽位固定不会前移）。换入状态与御主技能3换人
# 共用 swaps，声明之后的 skill / np / target / avatar 裸引用自动使用换入
# 槽位分区，跨回合持续；声明条目本身不点击、不生成任何子步骤。
# 值 = 名字或名字列表（同一回合多人离场按声明顺序逐个推断）；名字可带
# N号位 前缀指明同名多副本中离场的是哪一个
def _declare_dead(skill, troop, swaps):
    for field in (
        "skill",
        "master",
        "const",
        "target",
        "avatar",
        "pool",
        "index",
        "region",
    ):
        if skill.get(field) is not None:
            raise ValueError(
                f"Skill entry 'dead' is a declaration-only entry "
                f"(no click, no steps); it cannot be combined with "
                f"{field!r}: {skill!r}"
            )
    value = skill["dead"]
    if isinstance(value, str):
        names = [value.strip()]
    elif isinstance(value, list):
        names = [name.strip() if isinstance(name, str) else "" for name in value]
    else:
        names = []
    if not names or not all(names):
        raise ValueError(
            f"Skill entry 'dead' must be a non-empty name or a list of names: {value!r}"
        )
    for name in names:
        _infer_dead(name, troop, swaps)


# dead 声明的单个离场者 → 推断顶替者并记入 swaps（见 _declare_dead）。
# 离场槽位：换人状态优先（离场者可能是之前换入的后备，troop 位次仍是
# 后备），否则取 troop 前排位次；同名多副本须用 N号位 前缀指明离场者。
# 顶替者 = 未上过场（任一键无换人记录）的最小后备位次，FGO 后备按位次
# 顺序上场。推断不了（离场者不在前排也无换人记录、后备打光、同名多副本
# 歧义）响亮报错——与 _troop_zone 的显式 N号位 前缀逃生门衔接
def _infer_dead(name, troop, swaps):
    ref, position = _split_position_prefix(name)
    servant = servants.load_servants().resolve(ref)
    if servant is None:
        raise ValueError(
            f"dead 声明 {name!r}：{ref!r} 不是已登记角色，无法对照 troop 推断顶替者"
        )
    keys = [servants.normalize_name(key) for key in servant]
    swapped_slot = next((swaps[key] for key in keys if key in swaps), None)
    if swapped_slot is not None:
        # 离场者本人是之前换入的后备：当前槽位以换人状态为准
        slot = swapped_slot
        if position is not None and position != slot:
            raise ValueError(
                f"dead 声明 {name!r}：换人状态显示 {ref} 当前在 {slot} 号位，"
                f"与前缀 {position} 号位不一致"
            )
    else:
        front = sorted({p for key in keys for p in (troop.get(key) or []) if p <= 3})
        if not front:
            raise ValueError(
                f"dead 声明 {name!r}：{ref} 不在前排也没有换人记录，"
                f"无需声明离场（后备从者上场请用换人声明）"
            )
        if position is not None:
            if position not in front:
                raise ValueError(
                    f"dead 声明 {name!r}：troop 的 {position} 号位不是 "
                    f"{ref}（其前排位次 {front}）"
                )
            slot = position
        elif len(front) > 1:
            raise ValueError(
                f"dead 声明 {name!r}：{ref} 占多个前排位次 {front}"
                f"（同名多副本），请用 N号位 前缀指明离场者"
            )
        else:
            slot = front[0]
    incoming = _reserve_servant(troop, swaps, keys)
    if incoming is None:
        raise ValueError(
            f"dead 声明 {name!r}：后备已全部上场或阵亡，无法推断顶替者；"
            f"后续引用请直接写换入槽位前缀（如 3号位{ref}）"
        )
    # 按顶替者全部键（本名 + 昵称）记录，与 _infer_swap 同款：引用处可能
    # 写昵称（姑姑）也可能解析成规范名（喀耳刻），两个路径的查找键不同
    for key in incoming:
        swaps[servants.normalize_name(key)] = slot


# 未上场后备 → 顶替者 Servant：位次 > 3 且该位次从者的任一键都没有换人
# 记录（上过场 = 在 swaps 中，无论当前在前排还是已阵亡，都不会再次上场）。
# 同名多副本特例：离场者本人的另一份副本可直接顶替（前排那份刚离场）；
# 其余还占着前排位次的从者（前排副本仍活着）不参与顶替
def _reserve_servant(troop, swaps, departed_keys):
    by_position = {}
    for key, pos_list in troop.items():
        for pos in pos_list:
            if pos > 3:
                by_position.setdefault(pos, []).append(key)
    db = servants.load_servants()
    for pos in sorted(by_position):
        candidates = by_position[pos]
        if any(key in swaps for key in candidates):
            continue
        if set(candidates) & set(departed_keys):
            return db.resolve(candidates[0])
        if any(p <= 3 for key in candidates for p in (troop.get(key) or [])):
            continue
        return db.resolve(candidates[0])
    return None


# 从者 → 位次：对照 troop 校验。同名多副本（一个名字占多个位次）
# 时必须带 N号位 前缀；写前缀则校验该位次确实是该从者。
# max_zone：该引用字段的菜单槽位数上限（技能栏/立绘菜单 3、头像菜单 6）。
# post_swap：允许后备从者（ troop 位次全部 > max_zone）写 1-max_zone 的
# 换入后位次前缀——换人上场后占据被换下从者的槽位，位次无从校验，
# 前缀只当分区声明用。
# swaps：御主技能3换人声明推断的换入状态（归一化名 → 换入槽位）。
# 后备从者的裸引用直接用推断出的换入槽位；写了前缀则与推断结果互校，
# 不一致说明换人声明或前缀写错了
def _troop_zone(
    servant_name,
    position,
    troop,
    original_ref,
    context="skill 引用",
    max_zone=3,
    post_swap=False,
    swaps=None,
):
    positions = troop.get(servants.normalize_name(servant_name)) or []
    if not positions:
        raise ValueError(
            f"{context} {original_ref!r}：{servant_name!r} 不在 troop 中，"
            f"请把该从者加进 troop 或检查名字"
        )
    if position is not None and position > max_zone:
        raise ValueError(
            f"{context} {original_ref!r}：位次 {position} 超出范围，"
            f"该引用最多 {max_zone} 号位"
        )
    if position is None:
        if len(positions) > 1:
            raise ValueError(
                f"{context} {original_ref!r}：{servant_name!r} 占 troop 多个位次 "
                f"{positions}（自出/助战同名副本），请用 N号位 前缀消歧，"
                f"如 {positions[0]}号位{servant_name!r}"
            )
        zone = positions[0]
        if zone > max_zone:
            swapped = (swaps or {}).get(servants.normalize_name(servant_name))
            if swapped is not None and swapped <= max_zone:
                # 御主技能3换人已声明：换入者占据换下者的前排槽位，
                # 裸引用自动使用换入槽位分区
                return swapped
            raise ValueError(
                f"{context} {original_ref!r}：{servant_name!r} 是后备位次 "
                f"（{zone}号位），上场前没有可用的位次分区；若之后有换人"
                f"（御主技能3 + avatar: [换下, 换入]），请把本引用移到换人"
                f"之后即可自动使用换入槽位，否则写换入槽位前缀"
                f"（如 3号位{servant_name!r}）"
            )
        return zone
    if position not in positions:
        if (
            post_swap
            and all(pos > max_zone for pos in positions)
            and position <= max_zone
        ):
            # 后备从者的换入后位次：无法对照 troop 校验；已有换人推断时
            # 与之互校，前缀写错槽位会点错分区
            swapped = (swaps or {}).get(servants.normalize_name(servant_name))
            if swapped is not None and position != swapped:
                raise ValueError(
                    f"{context} {original_ref!r}：换人声明推断 {servant_name!r} "
                    f"换入 {swapped} 号位，与前缀 {position} 号位不一致，"
                    f"请检查 avatar 换人顺序（先换下、后换入）或前缀"
                )
            return position
        raise ValueError(
            f"{context} {original_ref!r}：troop 的 {position}号位 不是 "
            f"{servant_name!r}（它在 {positions} 位）"
        )
    return position


# 宝具引用 → 宝具卡槽位次：宝具卡槽按从者位次固定（只有前排 1-3），对照
# troop 校验。同名多副本（宝具卡面相同，模板区分不了位次）必须带 N号位
# 前缀消歧；后备从者换人声明（swaps，见 _troop_zone）后的裸引用自动使用
# 换入槽位；从者不在 troop 中时返回 None（无法定位卡槽，全屏识别兜底）
def _np_zone(servant_name, position, troop, original_ref, swaps=None):
    positions = troop.get(servants.normalize_name(servant_name)) or []
    if not positions:
        if position is not None:
            raise ValueError(
                f"np 引用 {original_ref!r}：{servant_name!r} 不在 troop 中，"
                f"无法定位宝具卡槽；请把该从者加进 troop 或去掉 N号位 前缀"
            )
        return None
    if position is not None and position > 3:
        raise ValueError(
            f"np 引用 {original_ref!r}：宝具卡槽只有前排 1-3 号位，"
            f"后备从者上场后请写换入槽位的 N号位 前缀"
        )
    if position is None:
        if len(positions) > 1:
            raise ValueError(
                f"np 引用 {original_ref!r}：{servant_name!r} 占 troop 多个位次 "
                f"{positions}（自出/助战同名副本），请用 N号位 前缀消歧，"
                f"如 {positions[0]}号位{servant_name!r}"
            )
        zone = positions[0]
        if zone > 3:
            swapped = (swaps or {}).get(servants.normalize_name(servant_name))
            if swapped is not None and swapped <= 3:
                # 御主技能3换人已声明：裸引用自动使用换入槽位分区
                return swapped
            raise ValueError(
                f"np 引用 {original_ref!r}：{servant_name!r} 是后备位次"
                f"（{zone}号位），上场前没有宝具卡槽；若之前有换人"
                f"（御主技能3 + avatar: [换下, 换入]），裸引用会自动使用"
                f"换入槽位，否则请写换入槽位前缀（如 3号位{servant_name!r}）"
            )
        return zone
    if position not in positions:
        if all(pos > 3 for pos in positions) and position <= 3:
            # 后备从者的换入后位次：无法对照 troop 校验；已有换人推断时
            # 与之互校，前缀写错槽位会点错分区
            swapped = (swaps or {}).get(servants.normalize_name(servant_name))
            if swapped is not None and position != swapped:
                raise ValueError(
                    f"np 引用 {original_ref!r}：换人声明推断 {servant_name!r} "
                    f"换入 {swapped} 号位，与前缀 {position} 号位不一致，"
                    f"请检查 avatar 换人顺序（先换下、后换入）或前缀"
                )
            return position
        raise ValueError(
            f"np 引用 {original_ref!r}：troop 的 {position}号位 不是 "
            f"{servant_name!r}（它在 {positions} 位）"
        )
    return position


# master 条目取值校验：只能是御主菜单里的技能序号 1/2/3
def _master_number(skill):
    value = skill.get("master")
    if isinstance(value, bool):
        raise ValueError(
            f"Skill entry 'master' must be 1, 2 or 3 (the Nth master skill "
            f"in the master menu), got {value!r}: {skill!r}"
        )
    try:
        number = int(value)
    except (TypeError, ValueError):
        number = None
    if number not in (1, 2, 3):
        raise ValueError(
            f"Skill entry 'master' must be 1, 2 or 3 (the Nth master skill "
            f"in the master menu), got {value!r}: {skill!r}"
        )
    return number


_FLOWS[FLOW_STANDARD_FARM] = _build_standard_farm


__all__ = ["FLOW_STANDARD_FARM", "expand_flow"]
