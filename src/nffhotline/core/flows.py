# 内置标准流程图：把周回外壳（助战 → 开始 → 战斗 → 结算）沉淀为
# 代码内置的图模板，任务文件只写每回合脚本。DSL 规则见 docs/task-yaml.md「标准周回 flow」

import re

from nffhotline.core import mystics, servants
from nffhotline.utils.paths import TEMPLATE_DIR

FLOW_STANDARD_FARM = "标准周回"

# 结算链与战斗节点的公共模板路径
_T_TOUCH = "基本/请点击游戏界面"
_T_START = "基本/开始任务"
_T_NEXT = "基本/下一步"
_T_ATTACK = "基本/attack"
_T_MASTER = "基本/御主技能"
_T_CONTINUOUS = "基本/连续出击"
_T_SILVER_APPLE = "基本/银苹果"
_T_GOLD_APPLE = "基本/金苹果"
_T_CONFIRM = "基本/决定"
_T_SKIP = "基本/跳过"
_T_YES = "基本/是"
# 跳过节点的最大平均色差：白字掩码模板走 CCORR（无均值减除，平坦亮区
# 置信度虚高），色差兜底——真命中 ~10，平坦区域 ~40+；白屏闪帧（色差
# ≈0）拦不住属已接受风险，点空后确认框不出现自然落回候选
_SKIP_MAX_COLOR_DIFF = 30
# mystic 检查链：选助战与开始任务之间的礼装核对节点 + 不符时的画面锚点兜底节点
_T_MYSTIC_CHECK = "检查礼装"
_T_MYSTIC_MISMATCH = "礼装不符"
# 礼装子步骤等待时长：编队画面送达后槽位图标即时渲染，超时即判定不符
_MYSTIC_CHECK_TIMEOUT = 2
# 苹果点击节点的最大平均色差：模板匹配分不开灰化图标（相关系数归一化了
# 亮度对比度），改用逐像素色差；实测值偏了看 [recognizer] 日志微调
_SILVER_APPLE_MAX_COLOR_DIFF = 15.0
_GOLD_APPLE_MAX_COLOR_DIFF = 15.0
_CARD_STEP_INTERVAL = 0.3  # 选卡槽位间的点击间隔，选中动画短可压快
TARGET_DOUBLE_DELAY = 0.5  # 第二击延迟：落在选卡动画里加速播放


# 内置 flow → 构建函数；type: flow 时取用，返回 {"entry": [...], "nodes": {...}}
_FLOWS = {}


# 展开 flow / repeat 任务为图任务；展开结果去掉 type 键保证幂等
def expand_flow(task):
    if not isinstance(task, dict) or not task.get("type"):
        return task
    kind = str(task["type"]).strip()
    if kind == "nodes":
        return task
    if kind == "repeat":
        if task.get("nodes"):
            print("[flow] task defines both 'type: repeat' and 'nodes'; using 'nodes'")
            return task
        built = _build_repeat(task)
        expanded = {key: value for key, value in task.items() if key != "type"}
        # _kind 供 UI 区分任务类别（如执行次数弹窗隐藏苹果勾选）
        expanded.update(
            {"_kind": "repeat", "entry": built["entry"], "nodes": built["nodes"]}
        )
        return expanded
    if kind != "flow":
        raise ValueError(
            f"Unknown type: {kind!r}, expected 'flow', 'repeat' or 'nodes'"
        )
    if task.get("nodes"):
        # 手写节点优先：两者同时存在时以 nodes 为准
        print("[flow] task defines both 'type: flow' and 'nodes'; using 'nodes'")
        return task
    built = _FLOWS[FLOW_STANDARD_FARM](task)
    expanded = {key: value for key, value in task.items() if key != "type"}
    expanded.update({"entry": built["entry"], "nodes": built["nodes"]})
    return expanded


# ---- 标准重复 ----


# repeat 任务构建：loop = 每轮重复的子步骤序列（复用子步骤语法）。
# 一次图执行 = 一轮：入口先查结束条件（until 命中即 end_reason 提前收束），
# 然后无条件进入执行节点跑一轮 loop，图收束后由 worker 的剩余轮数驱动
# 下一轮；轮间等待由 loop 首步自己的识别重试承担，无需触发模板
def _build_repeat(task):
    steps = task.get("loop")
    if not isinstance(steps, list) or not steps:
        raise ValueError("Repeat task requires a non-empty 'loop' list")
    for step in steps:
        if not isinstance(step, dict) or not step.get("template"):
            raise ValueError(
                f"Repeat 'loop' entries must be mappings with 'template': {step!r}"
            )
    # 无模板 = 无条件节点：不识别直接执行一轮 loop，只能处于候选末位
    nodes = {"执行": {"steps": steps, "next": []}}
    entry = ["执行"]
    until = task.get("until")
    if until is not None:
        if not isinstance(until, str) or not until.strip():
            raise ValueError(f"'until' must be a template path string: {until!r}")
        # 入口先查结束条件：命中即 end_reason 提前收束（worker 回退剩余轮数），
        # 不加 stable_seconds——锚点观察的收束不写 end_reason，会漏报
        nodes["结束检查"] = {
            "template": until.strip(),
            "action": "none",
            "end_reason": "结束条件达成",
            "_phase": "收尾",
            "next": [],
        }
        entry = ["结束检查", "执行"]
    return {"entry": entry, "nodes": nodes}


# ---- 标准周回 ----


# support → 指定助战从者：单个字符串。未指定把 default/ 下全部模板组成
# 逗号分隔的锚点池（任一出现即点最上方的命中，如 选助战 友情点锚点、
# 客将从者 NPC 标题）；指定用 specific/<名字> 专属描述文本模板，命中即
# 点击选中该条目。专属模板未截图加载即报错；返回 (名字或 None, 选助战
# 节点模板路径，锚点池为逗号分隔)
def _resolve_support(task):
    value = task.get("support")
    if value in (None, ""):
        default_dir = TEMPLATE_DIR / "助战池" / "default"
        anchors = sorted(path.stem for path in default_dir.glob("*.png"))
        if not anchors:
            raise ValueError("助战池/default 下没有任何锚点模板，请先截图")
        return None, ",".join(f"助战池/default/{name}" for name in anchors)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"'support' must be a single servant name, got: {value!r}")
    name = value.strip()
    template = f"助战池/specific/{name}"
    if not (TEMPLATE_DIR / f"{template}.png").is_file():
        raise ValueError(
            f"support {name!r}: 指定助战模板缺失 {template}.png，请先从助战"
            f"列表截图该从者的专属描述文本"
        )
    return name, template


# mystic → 礼装名：单个字符串（礼装只能指定一个），名称/昵称经礼装档案
# 解析（data/mystics/，只查档案不扫模板目录），未登记/模板 null 加载即报错；
# 缺省返回 None 表示不检查
def _resolve_mystic(task):
    value = task.get("mystic")
    if value in (None, ""):
        return None
    if not isinstance(value, str) or not value.strip():
        raise ValueError(
            f"'mystic' must be a single mystic code name "
            f"(registered in data/mystics/), got: {value!r}"
        )
    return mystics.resolve_mystic(value)["name"]


# mystic 检查链节点：检查礼装以开始任务按钮锚定编队画面——助战列表的
# 好友条目左下也显示礼装图标，不锚定会在编队画面送达前就误判（列表里
# 其他好友的礼装撞上就提前放行）。锚定命中后子步骤只识别礼装槽图标：
# 匹配 → next 开始任务；超时不匹配 → on_error 进礼装不符节点等待人工
# 更换（不收束，notify 弹系统通知，正确的图标出现即放行）。每轮选助战
# 后都检查——连续出击继承礼装，正确时只是一帧匹配的开销
def _mystic_node_map(mystic):
    if mystic is None:
        return {}
    return {
        _T_MYSTIC_CHECK: {
            "template": _T_START,
            "region": "右下",
            "action": "none",
            "steps": [
                {
                    "template": f"礼装池/{mystic}",
                    "mode": "none",
                    "timeout": _MYSTIC_CHECK_TIMEOUT,
                }
            ],
            "next": ["开始任务"],
            "on_error_next": [_T_MYSTIC_MISMATCH],
            "_phase": "准备",
        },
        _T_MYSTIC_MISMATCH: {
            "template": f"礼装池/{mystic}",
            "action": "none",
            "notify": (
                f"礼装不符：请手动更换御主礼装为「{mystic}」，替换完成后NFF继续为您服务♡"
            ),
            "next": ["开始任务"],
            "_phase": "准备",
        },
    }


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
    # troop 决定技能栏分区，否则共享技能图标会跨从者误命中
    troop = servants.resolve_troop(task.get("troop"))
    support, support_template = _resolve_support(task)
    mystic = _resolve_mystic(task)

    # 连刷次数与苹果策略都由共享状态仓驱动，UI 开始执行时写入：
    # remaining = 尚未开始的轮数；use_apples / no_apples 互斥的会话级开关
    nodes = {
        "选助战": {
            "template": support_template,
            # 未指定助战时是全屏锚点池（客将从者标题在左半屏），不能裁右半；
            # 指定助战时专属描述文本都落在条目右列，region 右避免左侧误命中
            "region": None if support is None else "右",
            # 指定助战时列表里没翻到不中止：宽限期后弹系统通知请人工
            # 翻页找到，图继续等待，命中即恢复
            **(
                {
                    "notify": (
                        f"指定助战「{support}」未在列表中找到，"
                        f"请手动翻页或更换好友列表，替换完成后NFF继续为您服务♡"
                    )
                }
                if support
                else {}
            ),
            # 指定礼装时经检查链过渡，开始任务不能同列——礼装不符时它
            # 会照常命中点击，绕过检查；不符路由由检查礼装的 on_error 承担
            "next": ([_T_MYSTIC_CHECK] if mystic else ["开始任务"]),
            # 周回外壳节点标记：无子步骤，执行进度落在「准备」锚点行
            "_phase": "准备",
        },
        "开始任务": {
            "template": _T_START,
            "region": "右下",
            "timeout": 3,
            "next": ["跳过演出", _battle_node(1), *_apple_nodes()],
            "_phase": "准备",
        },
        # 跳过链：开场 / 通关演出都可能挂跳过按钮，点它后在确认弹窗点"是"。
        # 开场演出可能排在选助战之前（入口候选也挂跳过演出），确认后的
        # 候选序覆盖演出前后两种落点。候选序即可选等待——按钮没出现就
        # 落回下一候选，不阻塞、无需超时。白屏闪帧假命中点空也无害，确
        # 认框不出现自然落回后续候选
        "跳过演出": {
            "template": _T_SKIP,
            # 按钮位置固定（两次截图实测均为 1126,12 起 142x56），region
            # 留 10px 抖动余量：右上大区域里战斗画面亮部会出一串 0.9+ 虚高
            # 候选，全靠色差兜底剔除，日志噪音大且留有误点窗口
            "region": "1116, 2, 1280, 76",
            "max_color_diff": _SKIP_MAX_COLOR_DIFF,
            "next": ["演出确认", "选助战", _battle_node(1), *_apple_nodes()],
            "_phase": "准备",
        },
        "演出确认": {
            "template": _T_YES,
            "next": ["选助战", _battle_node(1), *_apple_nodes()],
            "_phase": "准备",
        },
        "跳过收尾": {
            "template": _T_SKIP,
            # 位置同跳过演出：固定按钮邻域，见那里的注释
            "region": "1116, 2, 1280, 76",
            "max_color_diff": _SKIP_MAX_COLOR_DIFF,
            "next": ["收尾确认", "结算点屏"],
            "_phase": "收尾",
        },
        "收尾确认": {
            "template": _T_YES,
            # 跳过确认后可能直接回任务列表（结算点屏不出现），挂终点线
            # 锚点兜底收束；锚点 action=none 只观察不点击
            "next": ["结算点屏", "任务完成", "任务完成选关"],
            "_phase": "收尾",
        },
        **_mystic_node_map(mystic),
    }
    # swaps：换人/离场推断的换入槽位（归一化名 → 槽位），跨回合持续；
    # 声明之后的裸引用自动用换入槽位分区，无需手写 N号位 前缀
    swaps = {}
    for position, turn in enumerate(turns):
        battle = _battle_node(position + 1)
        if position + 1 < len(turns):
            next_candidates = [_battle_node(position + 2), "结算点屏"]
        else:
            # 通关演出可能挂跳过按钮，候选序 = 可选等待：没出现就落回结算
            next_candidates = ["跳过收尾", "结算点屏"]
        nodes[battle] = {
            "template": _T_ATTACK,
            "region": "右下",
            "action": "none",
            "steps": _battle_steps(turn_map[turn], troop, swaps),
            "next": next_candidates,
        }
    nodes.update(
        {
            # 结算链 = 点屏 ⇄ 下一步 循环，链尾不放选助战（它不出现在结算
            # 画面）；收束走正向终点线：连续出击 / 任务完成 / 任务完成选关，
            # 终点线不出现就一直等，不用静默宽限期猜收尾
            "结算点屏": {
                "template": _T_TOUCH,
                "region": "下",
                # 盲点限次：跨轮累计，轮次边界由连续出击的 reset_exec 重置
                "max_times": 50,
                "next": [
                    "任务完成",
                    "任务完成选关",
                    # 点完战利品才播的通关剧情：跳过按钮要挂进结算循环候选，
                    # 只挂战斗节点收不到（见下方跳过收尾注释）
                    "跳过收尾",
                    "结算关闭",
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
                    "跳过收尾",
                    "结算关闭",
                    "结算点屏",
                    "结算下一步",
                    "连续出击",
                ],
                "_phase": "收尾",
            },
            # 结算弹窗关闭（奖励/通知弹窗的 × 按钮）：点掉弹窗回到结算
            # 画面；与点屏同属结尾可能出现的点击内容，挂进结算链候选
            "结算关闭": {
                "template": "基本/关闭r",
                "next": [
                    "任务完成",
                    "任务完成选关",
                    "跳过收尾",
                    "结算点屏",
                    "结算下一步",
                    "连续出击",
                ],
                "_phase": "收尾",
            },
            # 连续出击：剩余轮数决定点还是不点；体力不足时由苹果节点接管
            "连续出击": {
                "template": _T_CONTINUOUS,
                "store_cost": "remaining",
                "stable_seconds": 3,
                "reset_exec": ["结算点屏"],  # 轮次边界重置轮内限次
                "next": ["选助战", *_apple_nodes()],
                "_phase": "收尾",
            },
            # 任务完成（终点线锚点）：自由关卡回地图 = 全部轮次收束
            "任务完成": {
                "template": _T_START,
                "region": "右下",
                "action": "none",
                "stable_seconds": 3,
                "next": [],
                "_phase": "收尾",
            },
            # 任务完成选关（终点线锚点）：主线/幕间打完回任务列表画面
            # （左上角关闭按钮）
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
    # 入口挂跳过演出：开场演出可能在选助战之前播放
    return {"entry": ["选助战", "跳过演出"], "nodes": nodes}


# 银苹果在金苹果之前 = 优先银色；苹果耗尽兜底
def _apple_nodes():
    return ["银苹果", "金苹果", "苹果耗尽", "体力不足银", "体力不足金"]


# use_apples：点苹果补体力继续本轮（max_color_diff 过滤灰化苹果）；
# no_apples：只识别弹窗不点击，经 end_reason 正常收束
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


# 全角/半角逗号都视为分隔符（全角逗号不是 YAML 分隔符，需再拆）
def _split_names(value):
    return [part.strip() for part in re.split(r"[,，]", str(value)) if part.strip()]


# 回合脚本条目 → 节点子步骤列表（复用 task_executor 的步骤语法）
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

        # cards = 选卡槽位序列：字符串单目标 / 数组候选范围 / {np: 名} 宝具；
        # 相邻槽位候选范围可安全重叠（已选中的卡不再命中）
        for entry in cards:
            if isinstance(entry, dict) and entry.get("np"):
                # 宝具：候选名走角色档案解析；名字可带 N号位 前缀限定
                # 宝具卡槽分区（同名多副本宝具卡面相同，靠分区区分）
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
                        # 裸宝具名定位不了文件，未登记角色直接报错
                        raise ValueError(
                            f"np 引用 {name!r}：{ref!r} 不是已登记角色，"
                            f"请先用 scripts/data/servant.py 建档案并登记宝具模板"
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


# 技能条目 → 子步骤列表：本体点击 + 可选 target / avatar 子步骤。
# 条目只支持 skill / master / const；识别区域按 troop 位次自动限定，
# 同名多副本用 "N号位名字/技能号" 前缀消歧；动画加速内化为双击/延后双击
def _skill_steps(skill, troop, swaps=None):
    if not isinstance(skill, dict):
        raise ValueError(f"Skill entry must be a mapping, got {skill!r}")
    if skill.get("center") is not None:
        raise ValueError(
            f"'center' field is removed; animation acceleration is applied "
            f"automatically (double / delayed double): {skill!r}"
        )
    # 位次分区替代手写定位：index 随匹配数漂移，手填坐标易错
    for field in ("index", "region"):
        if skill.get(field) is not None:
            raise ValueError(
                f"skill 条目不再支持 {field!r}：troop 声明位次后按从者自动限定"
                f"技能栏分区；同名多副本用 N号位 前缀消歧（如 1号位所长/2）: {skill!r}"
            )

    # dead：离场声明条目，不点击只更新换人状态，见 _declare_dead
    if skill.get("dead") is not None:
        _declare_dead(skill, troop, swaps if swaps is not None else {})
        return []

    # const：无识别的固定点击，原样透传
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
        # 角色引用 → 技能池模板，多图标变体并列任一命中；名字可带 N号位 前缀
        ref, position = _split_position_prefix(str(skill["skill"]))
        resolved = servants.resolve_skill(ref)
        # 换人声明之后的裸引用自动用换入槽位分区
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
        # 菜单点击与 Master<N> 坐标点击共用表格一行（_merge_prev 并入）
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
        # 技能本体在御主菜单里位置固定，命名坐标点直接点击
        body = {"template": f"Master{master_number}", "_merge_prev": True}
        steps.append(body)

    target = skill.get("target")
    avatar = skill.get("avatar")
    if target and avatar:
        raise ValueError(
            f"Skill entry 'target' and 'avatar' are mutually exclusive "
            f"(target matches portraits, avatar matches icons): {skill!r}"
        )
    # target 扫立绘、avatar 扫头像；名字可带 N号位 前缀消歧
    # （同名多副本立绘/头像相同，靠分区区分）
    field, value = ("target", target) if target else ("avatar", avatar)
    if value:
        # target 列表 = 任一命中只点一次；avatar 列表 = 顺序点击
        # （换人先换下、再换入）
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
        # 目标名优先走角色档案解析；标签并入技能行不单独渲染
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
        # 御主技能3 + 两名头像 = 换人声明，推断换入槽位记入 swaps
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
                # 换人选完须点「进行更替」确认；延后双击挂在确认步上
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
            # N号位 前缀：识别区域限定为该位次的菜单槽位分区
            target_step["region"] = (
                f"{zone}号目标" if field == "target" else f"{zone}号头像"
            )
        steps.append(target_step)
    else:
        # 无 target / avatar：双击本体，第二击加速动画
        body["double"] = True
    return steps


# 引用的名字段剥出位次前缀："1号位所长/2" → ("所长/2", 1)
def _split_position_prefix(ref):
    parts = [part.strip() for part in ref.split("/")]
    match = re.fullmatch(r"([1-6])号位(.+)", parts[0])
    if match:
        parts[0] = match.group(2).strip()
        return "/".join(parts), int(match.group(1))
    return "/".join(parts), None


# 御主技能3 + avatar 两名 → 推断换入槽位记入 swaps；推断不了静默跳过，
# 引用合法性仍由 _troop_zone / _np_zone 校验兜底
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
    # 按全部键（本名 + 昵称）记录：引用处可能写昵称也可能解析成规范名
    for key in incoming["servant"]:
        swaps[servants.normalize_name(key)] = slot


# dead 离场声明 → 前排离场、后备顶替，记入 swaps（与换人共用，跨回合
# 持续）；条目本身不点击不生成子步骤。值 = 名字或名字列表，可带 N号位 前缀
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


# dead 声明的单个离场者 → 推断顶替者并记入 swaps。离场槽位换人状态
# 优先，否则取 troop 前排位次；顶替者 = 未上场的最小后备位次；
# 推断不了响亮报错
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
    # 按顶替者全部键（本名 + 昵称）记录，与 _infer_swap 同款
    for key in incoming:
        swaps[servants.normalize_name(key)] = slot


# 未上场后备 → 顶替者：位次 > 3 且任一键无换人记录；
# 离场者本人的另一份副本可直接顶替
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


# 从者 → 位次：对照 troop 校验，同名多副本须带 N号位 前缀。
# max_zone：菜单槽位上限（技能栏/立绘 3、头像 6）；post_swap：允许后备
# 写换入后位次前缀；swaps：换入状态，裸引用自动用换入槽位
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
                return swapped  # 换人已声明，裸引用用换入槽位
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
            # 换入后位次无法对照 troop 校验，与换人推断互校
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


# 宝具引用 → 宝具卡槽位次：卡槽按从者位次固定（只有前排 1-3），对照
# troop 校验；后备换人后的裸引用自动用换入槽位；不在 troop 返回 None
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
                return swapped  # 换人已声明，裸引用用换入槽位
            raise ValueError(
                f"np 引用 {original_ref!r}：{servant_name!r} 是后备位次"
                f"（{zone}号位），上场前没有宝具卡槽；若之前有换人"
                f"（御主技能3 + avatar: [换下, 换入]），裸引用会自动使用"
                f"换入槽位，否则请写换入槽位前缀（如 3号位{servant_name!r}）"
            )
        return zone
    if position not in positions:
        if all(pos > 3 for pos in positions) and position <= 3:
            # 换入后位次无法对照 troop 校验，与换人推断互校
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
