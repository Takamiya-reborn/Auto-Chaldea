# 从 Mooncell 生成从者档案骨架：python scripts/data/servant.py <Mooncell页面名>
# 参数即 https://fgo.wiki/w/<参数> 的页面名（支持重定向页，如 杀狐 → 光之高扬斯卡娅）。
# 名称按 wiki 页面名取：页面标题带括号后缀时（同名不同职介，如 幼体／提亚马特(Archer)）
# 含后缀，避免与本体档案的名称/昵称键冲突。
# 自动字段：名称/昵称/职介/技能名注释
# 名字字段里的 wiki 标记自动还原成显示文本：{{黑幕|X}}/{{ruby|X|...}} 取 X，
# 删 HTML 注释/标签，[[链接]] 取显示文本（如 山鲁佐德/志度内的卡面名带标记）
# 人工字段：图标/模板 映射（骨架里全部 null，生成后按提示补截图归属）
#
#   python scripts/data/servant.py 光之高扬斯卡娅            # 生成档案
#   python scripts/data/servant.py 杀狐 --print              # 只打印不落盘
#   python scripts/data/servant.py 摩根                      # 档案已存在时合并更新（见下）
#   python scripts/data/servant.py 摩根 --force              # 覆盖重建（丢手工编辑，慎用）
#   python scripts/data/servant.py check                     # 模板体检（孤儿截图/头像配对）
#
# 已有档案时的合并更新规则（游戏版本更新后重跑同一页面即可）：
#   昵称：本地与 wiki 取并集，本地已有的顺序不变
#   技能/宝具：只把注释刷新为 wiki 最新名称（强化链），取值一律不动

import argparse
import json
import re
import sys
import urllib.parse
import urllib.request
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
SERVANT_DIR = REPO_ROOT / "data" / "servants"
TEMPLATE_DIR = REPO_ROOT / "assets" / "template"
WIKI_BASE = "https://fgo.wiki/"
API = WIKI_BASE + "api.php"

# Windows 文件名非法字符（从者名一般不含，出现时替换并提示）
ILLEGAL_FILENAME = re.compile(r'[\\/:*?"<>|]')

try:
    sys.stdout.reconfigure(errors="replace")
except (AttributeError, ValueError):
    pass


def api(params):
    query = urllib.parse.urlencode({**params, "format": "json"})
    request = urllib.request.Request(
        f"{API}?{query}", headers={"User-Agent": "auto-chaldea-servant/0.1"}
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            return json.load(response)
    except (OSError, ValueError) as error:
        raise SystemExit(f"Mooncell 请求失败：{error}")


def fetch_wikitext(page):
    # 参数 = /w/<页面名>；redirects=1 使命名页（杀狐等昵称页）落到正式从者页
    data = api({"action": "parse", "page": page, "prop": "wikitext", "redirects": "1"})
    parse = data.get("parse") or {}
    text = (parse.get("wikitext") or {}).get("*") or ""
    if data.get("error") or not text:
        raise SystemExit(f"页面不存在或拉取失败：{WIKI_BASE}{urllib.parse.quote(page)}")
    return parse.get("title") or page, text


def template_blocks(text, head):
    # 抓取以 head（如 "{{宝具\n"）开头的完整模板块，花括号配对支持嵌套子模板
    blocks, start = [], text.find(head)
    while start != -1:
        depth, end = 0, start
        while end < len(text):
            if text.startswith("{{", end):
                depth += 1
                end += 2
            elif text.startswith("}}", end):
                depth -= 1
                end += 2
                if depth == 0:
                    break
            else:
                end += 1
        if depth == 0:
            blocks.append(text[start:end])
        start = text.find(head, end)
    return blocks


def block_params(block):
    # 模板块首行之后的 |key=value → dict（跨行值/嵌套子模板忽略，字段逐行书写）
    params = {}
    for line in block.splitlines()[1:]:
        if line.startswith("|"):
            key, _, value = line[1:].partition("=")
            params[key.strip()] = value.strip()
    return params


def clean_markup(value):
    # 名字字段里的 Mooncell 内联标记还原为显示文本；嵌套模板循环处理到不再变化
    value = re.sub(r"<!--.*?-->", "", value, flags=re.DOTALL)
    while True:
        cleaned = re.sub(r"\{\{ruby\|([^{}|]+)[^{}]*\}\}", r"\1", value)
        cleaned = re.sub(r"\{\{黑幕\|([^{}]+)\}\}", r"\1", cleaned)
        if cleaned == value:
            break
        value = cleaned
    value = re.sub(r"\[\[([^|\]]*)\|([^\]]*)\]\]", r"\2", value)
    value = re.sub(r"\[\[([^\]]*)\]\]", r"\1", value)
    value = re.sub(r"<[^>]*>", "", value)
    return value.strip()


def parse_skill_names(text):
    # '''技能N（开放条件）''' 标记槽位；{{持有技能|分类|中文名|...}} 收集中文名，
    # 同槽位多个 = 强化链（含 Mooncell tabber 分形态描述）
    slots, current = {}, None
    pattern = re.compile(r"'''\s*技能(\d)（|\{\{持有技能\|([^|\n]*)\|([^|\n]*)\|")
    for match in pattern.finditer(text):
        if match.group(2) is None:
            current = match.group(1)
            slots.setdefault(current, [])
        elif current:
            name = clean_markup(match.group(3))
            if name and name not in slots[current]:
                slots[current].append(name)
    return slots


def parse_np_names(text):
    # {{宝具|中文名=...}} 取宝具名；多个 = 强化链（灵根强化前后名字不同）
    names = []
    for block in template_blocks(text, "{{宝具\n"):
        name = clean_markup(block_params(block).get("中文名") or "")
        if name and name not in names:
            names.append(name)
    return names


def parse_servant(title, text):
    base_blocks = template_blocks(text, "{{基础数值\n")
    base = block_params(base_blocks[0]) if base_blocks else {}
    if not base:
        raise SystemExit(f"页面 {title!r} 不是从者页面（没有 基础数值 模板）")

    name = clean_markup(base.get("中文名") or title)
    # 页面标题在 中文名 之外带括号后缀（同名不同职介，如 幼体／提亚马特(Archer)）
    # 时，名称按 wiki 页面名（含后缀）取，避免与本体档案的键冲突
    if (
        title != name
        and title.startswith(name)
        and re.search(r"[（(][^）)]*[)）]$", title)
    ):
        name = title
    class_name = (base.get("职阶") or "").strip()
    if not class_name:
        raise SystemExit(f"页面 {title!r} 缺少 职阶 字段")
    aliases = [
        clean_markup(a)
        for a in re.split(r"[,，、]", base.get("昵称") or "")
        if a.strip()
    ]

    return {
        "name": name,
        "class": class_name,
        "aliases": aliases,
        "skills": parse_skill_names(text),
        "nps": parse_np_names(text),
    }


def build_yaml(info):
    lines = [
        "# 由 scripts/data/servant.py 生成",
        "",
        f"名称: {info['name']}",
    ]
    if info["aliases"]:
        lines.append(f"昵称: [{', '.join(info['aliases'])}]")
    lines.append(f"职介: {info['class']}")
    lines.append("")
    lines.append("技能:")
    for slot in ("1", "2", "3"):
        names = info["skills"].get(slot) or []
        comment = f"   # {'，'.join(names)}" if names else ""
        lines.append(f"  {slot}: null{comment}")
    lines.append("")
    lines.append("宝具:")
    np_comment = f"   # {'，'.join(info['nps'])}" if info["nps"] else ""
    lines.append(f"  模板: null{np_comment}")
    return "\n".join(lines) + "\n"


def parse_flow_list(text):
    # "[a, b, c]" → ["a", "b", "c"]；裸标量按单项，空/null 按空列表
    text = text.strip()
    if text.startswith("[") and text.endswith("]"):
        return [item.strip() for item in text[1:-1].split(",") if item.strip()]
    if text and text != "null":
        return [text]
    return []


def update_yaml(existing_text, info, target):
    # 已有档案的合并更新：只动可自动推导的字段，全部手工取值原样保留
    lines = existing_text.rstrip("\n").splitlines()
    changes = []

    expected_filename = ILLEGAL_FILENAME.sub("＿", info["name"])
    if target.stem != expected_filename or target.parent.name != info["class"]:
        raise SystemExit(
            f"档案路径 {target} 与查询从者 "
            f"{info['class']}/{expected_filename}.yaml 不一致"
        )

    def sync_identity_field(key, value, insert_after=None):
        prefix = f"{key}:"
        for index, line in enumerate(lines):
            if line.startswith(prefix):
                if line[len(prefix) :].strip() != value:
                    lines[index] = f"{prefix} {value}"
                    changes.append(f"{key}已同步: {value}")
                return

        if insert_after is None:
            index = 0
            while index < len(lines) and (
                lines[index].startswith("#") or not lines[index].strip()
            ):
                index += 1
        else:
            index = next(
                (i + 1 for i, line in enumerate(lines) if line.startswith(insert_after)),
                0,
            )
        lines.insert(index, f"{prefix} {value}")
        changes.append(f"{key}已按档案路径补回: {value}")

    sync_identity_field("名称", info["name"])
    sync_identity_field("职介", info["class"], insert_after="名称:")

    # 昵称：并集，本地顺序在前
    for index, line in enumerate(lines):
        if line.startswith("昵称:"):
            local = parse_flow_list(line[len("昵称:") :])
            merged = local + [a for a in info["aliases"] if a not in local]
            if merged != local:
                lines[index] = f"昵称: [{', '.join(merged)}]"
                changes.append(
                    f"昵称新增: {', '.join(a for a in merged if a not in local)}"
                )
            break

    def refresh_comment(prefix, line, names):
        # 保留取值，仅把 # 注释刷新为 wiki 最新名称；无变化则返回 None
        match = re.match(rf"^(\s*{prefix}:)(.*?)(\s+#.*)?$", line)
        if not match:
            return None, None
        value = match.group(2).strip()
        comment = f" # {'，'.join(names)}" if names else ""
        updated = (
            f"{match.group(1)} {value}{comment}"
            if value
            else f"{match.group(1)}{comment}"
        )
        if updated == line.rstrip():
            return line, None
        return updated, value

    # 技能：只刷新注释，取值不动
    skill_changes = []
    in_skills = False
    for index, line in enumerate(lines):
        if line.strip() == "技能:":
            in_skills = True
            continue
        if in_skills and line.strip() == "":
            break
        if in_skills:
            match = re.match(r"^\s*(\d):", line)
            if not match:
                continue
            slot = match.group(1)
            updated, value = refresh_comment(
                r"\d", line, info["skills"].get(slot) or []
            )
            if updated is None:
                continue
            if value is None:
                continue
            lines[index] = updated
            skill_changes.append(slot)
    if skill_changes:
        changes.append(f"技能注释已刷新（取值不变）: 槽位 {', '.join(skill_changes)}")

    # 宝具：只刷新注释，模板取值不动
    in_np = False
    for index, line in enumerate(lines):
        if line.strip() == "宝具:":
            in_np = True
            continue
        if in_np and line.strip() == "":
            break
        if in_np and line.strip().startswith("模板:"):
            updated, _ = refresh_comment("模板", line, info["nps"])
            if updated is not None:
                lines[index] = updated
                changes.append("宝具注释已刷新（模板取值不变）")
            break

    return "\n".join(lines) + "\n", changes


def scan_local_templates():
    # 扫描本地模板库存，提示可归属的截图；归属判断仍需人工
    print()
    print("本地模板库存（归属需人工确认后填入档案）：")
    pool = sorted((TEMPLATE_DIR / "技能池").glob("skill_*.png"))
    numbers = [p.stem for p in pool]
    print(f"  技能池: {', '.join(numbers) if numbers else '（空）'}")
    portrait_dir = TEMPLATE_DIR / "角色池"
    if portrait_dir.is_dir():
        for directory in sorted(portrait_dir.iterdir()):
            if directory.is_dir():
                files = [p.stem for p in sorted(directory.glob("*.png"))]
                if files:
                    print(f"  角色池/{directory.name}: {', '.join(files)}")


def _stem_remainder(stem, base):
    # portraitN / portrait_形态名 → N / 形态名；非法前缀返回 None
    if stem.startswith(base + "_"):
        remainder = stem[len(base) + 1 :]
    elif stem.startswith(base) and len(stem) > len(base):
        remainder = stem[len(base) :]
    else:
        return None
    return remainder or None


def run_check():
    # 体检：角色池目录对账（命名 / 孤儿截图 / 头像配对）；立绘由目录扫描解析，
    # 档案不再登记，存在即有效
    sys.path.insert(0, str(REPO_ROOT / "src"))
    from auto_chaldea.core.servants import load_servants
    from auto_chaldea.utils.paths import TEMPLATE_DIR

    db = load_servants(force=True)
    problems, todos = [], []
    seen = set()
    for key in db.registered_keys():
        servant = db.resolve(key)
        if servant.name in seen:
            continue
        seen.add(servant.name)
        directory = TEMPLATE_DIR / "角色池" / servant.name
        disk = (
            {p.stem for p in directory.glob("*.png")} if directory.is_dir() else set()
        )

        # 宝具卡面按角色归档：角色池/<角色名>/宝具/<宝具名>.png，模板值即文件名
        np_directory = directory / "宝具"
        np_disk = (
            {p.stem for p in np_directory.glob("*.png")}
            if np_directory.is_dir()
            else set()
        )
        if servant.np_templates is None:
            if np_disk:
                problems.append(f"{servant.name}: 宝具/ 已有卡面但 模板 未登记宝具名")
            else:
                todos.append(f"{servant.name}: 宝具卡面待截图登记（宝具.模板）")
        else:
            for template in servant.np_templates:
                if template not in np_disk:
                    problems.append(
                        f"{servant.name}: 宝具模板 {template!r} → "
                        f"角色池/{servant.name}/宝具/{template}.png 不存在"
                    )
            for stem in sorted(np_disk):
                if stem not in servant.np_templates:
                    problems.append(
                        f"{servant.name}: 宝具/{stem}.png 未被 模板 登记"
                        f"（强化改名请并列列表）"
                    )

        # 立绘/头像按前缀纯目录对账：非 portrait*/avatar* 命名的文件 = 归属或命名有误
        # （宝具在 宝具/ 子目录单独对账；垃圾文件这里兜底暴露）
        for stem in sorted(disk):
            if not stem.startswith(("portrait", "avatar")):
                problems.append(
                    f"{servant.name}: {stem}.png 未按 portrait*/avatar* 命名"
                    f"（归属或命名有误）"
                )

        # 头像与立绘按余部（阶段号/形态名）配对；头像可选，缺失只进待补
        portraits = {
            rem: stem
            for rem, stem in (
                (_stem_remainder(s, "portrait"), s)
                for s in disk
                if s.startswith("portrait")
            )
            if rem
        }
        avatars = {
            rem: stem
            for rem, stem in (
                (_stem_remainder(s, "avatar"), s)
                for s in disk
                if s.startswith("avatar")
            )
            if rem
        }
        for remainder, stem in sorted(portraits.items()):
            if remainder not in avatars:
                todos.append(
                    f"{servant.name}: 待截图（可选）"
                    + (
                        f"avatar_{remainder}.png"
                        if stem.startswith("portrait_")
                        else f"avatar{remainder}.png"
                    )
                )
        for remainder, stem in sorted(avatars.items()):
            # 头像与立绘严格一一对应：avatarN ↔ portraitN，avatar_形态名 ↔ portrait_形态名
            if remainder not in portraits:
                problems.append(f"{servant.name}: {stem}.png 没有对应的立绘")

    for problem in problems:
        print(f"  ✗ {problem}")
    for todo in todos:
        print(f"  □ {todo}")
    print()
    if problems or todos:
        print(f"检查完成：问题 {len(problems)} 项，待补 {len(todos)} 项")
    else:
        print("检查通过 ✓")


def main():
    parser = argparse.ArgumentParser(
        description="从 Mooncell 页面生成 data/servants/<职介>/<名称>.yaml 档案骨架"
    )
    parser.add_argument(
        "page", help="Mooncell 页面名（https://fgo.wiki/w/<页面名>）；check = 模板体检"
    )
    parser.add_argument(
        "--force", action="store_true", help="已有档案时覆盖重建（丢手工编辑）"
    )
    parser.add_argument("--print", action="store_true", help="只打印骨架，不写文件")
    args = parser.parse_args()

    if args.page == "check":
        run_check()
        return

    title, text = fetch_wikitext(args.page)
    info = parse_servant(title, text)

    filename = ILLEGAL_FILENAME.sub("＿", info["name"])
    if filename != info["name"]:
        print(f"提示：名称从者名含非法文件名字符，文件名已替换为 {filename!r}")
    target = SERVANT_DIR / info["class"] / f"{filename}.yaml"

    existing = target.read_text(encoding="utf-8") if target.exists() else None
    if existing is None or args.force:
        yaml_text = build_yaml(info)
        changes = []
        mode = "重建" if args.force and existing is not None else "生成"
    else:
        yaml_text, changes = update_yaml(existing, info, target)
        mode = "更新"

    if args.print:
        print(f"---- {target.relative_to(REPO_ROOT)} ----")
        print(yaml_text, end="")
    else:
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(yaml_text, encoding="utf-8")
        print(f"已{mode}：{target.relative_to(REPO_ROOT)}")
        for change in changes:
            print(f"  - {change}")

    print()
    print(f"名称={info['name']}  职介={info['class']}  昵称={info['aliases'] or '无'}")
    if mode == "更新":
        print("合并更新完成：手工取值（技能/宝具）未改动")
    else:
        print("待人工登记：技能图标 / 宝具模板（骨架中均为 null）")
        print(
            "立绘约定：截图放 角色池/<名称>/portrait<N>.png（灵衣为 portrait_<形态名>.png，"
            "头像为 avatar*.png），截好即自动生效，档案不登记立绘"
        )
        print(
            "宝具约定：卡面放 角色池/<名称>/宝具/<宝具名>.png，档案 宝具.模板 填宝具名"
        )
    scan_local_templates()

    if not args.print:
        # 生成后立即用档案加载器校验，结构问题当场暴露
        sys.path.insert(0, str(REPO_ROOT / "src"))
        try:
            from auto_chaldea.core.servants import load_servants

            load_servants(force=True)
            print()
            print("档案校验通过 ✓")
        except Exception as error:  # noqa: BLE001 — 校验失败原样报告
            print()
            print(f"档案校验失败：{error}")


if __name__ == "__main__":
    main()
