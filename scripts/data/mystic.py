# 从 Mooncell「御主装备」页面生成礼装档案骨架：python scripts/data/mystic.py <礼装名>
# Mooncell 没有独立礼装页面，全部礼装集中在一页（魔术礼装 重定向到 御主装备），
# 每个礼装一个 {{魔术礼装|中文名称=...}} 块。自动字段：名称/简介；
# 人工字段：昵称（wiki 无此字段，任务 mystic 字段支持按昵称引用）、
# 模板（截图归属，礼装池/<图片名>.png，骨架在同名图片已存在时预填，否则 null 待截图）。
#
#   python scripts/data/mystic.py 决战用迦勒底制服        # 生成档案
#   python scripts/data/mystic.py 决战用迦勒底制服 --print # 只打印不落盘
#   python scripts/data/mystic.py 决战用迦勒底制服 --force # 覆盖重建（丢手工编辑）
#   python scripts/data/mystic.py check                   # 档案 ↔ 礼装池 对账
#
# 已有档案时的合并更新规则（同 servant.py）：简介刷新为 wiki 最新，
# 昵称 / 模板为人工字段一律不动

import argparse
import sys
from pathlib import Path

import servant

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "src"))

from auto_chaldea.core.mystics import load_mystics

MYSTIC_DIR = REPO_ROOT / "data" / "mystics"
MYSTIC_TEMPLATE_DIR = REPO_ROOT / "assets" / "template" / "礼装池"

# 全部礼装的宿主页面
WIKI_PAGE = "御主装备"


def fetch_all_blocks():
    title, text = servant.fetch_wikitext(WIKI_PAGE)
    blocks = []
    for block in servant.template_blocks(text, "{{魔术礼装\n"):
        params = servant.block_params(block)
        name = servant.clean_markup(params.get("中文名称") or "")
        if name:
            blocks.append((name, block))
    return title, blocks


def pick_block(name, blocks):
    for block_name, block in blocks:
        if block_name == name:
            return block
    available = ", ".join(block_name for block_name, _ in blocks)
    raise SystemExit(f"页面 {WIKI_PAGE!r} 中没有礼装 {name!r}；可选：{available}")


def parse_mystic(name, block):
    params = servant.block_params(block)
    # 中文简介内的 <br> 是换行样式标记，还原为中文分号
    summary = servant.clean_markup(
        (params.get("中文简介") or "").replace("<br>", "；").replace("<br/>", "；")
    )
    return {"name": name, "summary": summary}


def build_yaml(info):
    # 同名图片已在礼装池时预填 模板，否则 null 待截图（人工确认归属后登记）；
    # 生成内容不带注释，字段说明见 docs/task-yaml.md「礼装档案」
    captured = (MYSTIC_TEMPLATE_DIR / f"{info['name']}.png").exists()
    template = info["name"] if captured else "null"
    lines = [
        f"名称: {info['name']}",
        "昵称: []",
    ]
    if info["summary"]:
        lines.append(f"简介: {info['summary']}")
    lines.append(f"模板: {template}")
    return "\n".join(lines) + "\n"


def update_yaml(existing_text, info):
    # 合并更新：只刷新简介（wiki 可自动推导），昵称 / 模板人工字段不动
    lines = existing_text.rstrip("\n").splitlines()
    changes = []

    for line in lines:
        if line.startswith("名称:"):
            local_name = line[len("名称:") :].strip()
            if local_name != info["name"]:
                raise SystemExit(
                    f"档案 {local_name!r} 与页面礼装 {info['name']!r} 不一致，"
                    "请确认礼装名（确要重建请用 --force）"
                )
            break

    if info["summary"]:
        for index, line in enumerate(lines):
            if line.startswith("简介:"):
                updated = f"简介: {info['summary']}"
                if updated != line.rstrip():
                    lines[index] = updated
                    changes.append("简介已刷新")
                break
        else:
            changes.append("简介新增")

    return "\n".join(lines) + "\n", changes


def run_check():
    # 体检：档案 模板 字段 ↔ 礼装池图片对账（null = 待截图；登记无图 = 引用会失败；
    # 图无档案 = 孤儿图）；加载校验（名称/昵称唯一性）顺带执行
    db = load_mystics(force=True)
    problems, todos = [], []
    registered = set()
    for key in db.registered_keys():
        mystic = db.resolve(key)
        if mystic.name in registered:
            continue
        registered.add(mystic.name)
        if mystic.template is None:
            todos.append(
                f"{mystic.name}: 模板 待截图登记（礼装池/<图片名>.png，"
                f"从助战选择画面的礼装槽位截取）"
            )
        elif not (MYSTIC_TEMPLATE_DIR / f"{mystic.template}.png").exists():
            problems.append(
                f"{mystic.name}: 模板 {mystic.template!r} → "
                f"礼装池/{mystic.template}.png 不存在"
            )

    if MYSTIC_TEMPLATE_DIR.is_dir():
        for png in sorted(MYSTIC_TEMPLATE_DIR.glob("*.png")):
            if png.stem not in registered:
                problems.append(f"{png.name}: 未被任何礼装档案登记")

    for problem in problems:
        print(f"  ✗ {problem}")
    for todo in todos:
        print(f"  □ {todo}")
    print()
    if problems or todos:
        print(f"检查完成：问题 {len(problems)} 项，待补 {len(todos)} 项")
    else:
        print(f"检查通过 ✓（礼装档案 {len(registered)} 份）")


def main():
    parser = argparse.ArgumentParser(
        description="从 Mooncell 御主装备页面生成 data/mystics/<名称>.yaml 档案骨架"
    )
    parser.add_argument(
        "name",
        help="礼装名（{{魔术礼装}} 块的 中文名称）；check = 档案对账",
    )
    parser.add_argument(
        "--force", action="store_true", help="已有档案时覆盖重建（丢手工编辑）"
    )
    parser.add_argument("--print", action="store_true", help="只打印骨架，不写文件")
    args = parser.parse_args()

    if args.name == "check":
        run_check()
        return

    _, blocks = fetch_all_blocks()
    block = pick_block(args.name, blocks)
    info = parse_mystic(args.name, block)

    filename = servant.ILLEGAL_FILENAME.sub("＿", info["name"])
    target = MYSTIC_DIR / f"{filename}.yaml"

    existing = target.read_text(encoding="utf-8") if target.exists() else None
    if existing is None or args.force:
        yaml_text = build_yaml(info)
        changes = []
        mode = "重建" if args.force and existing is not None else "生成"
    else:
        yaml_text, changes = update_yaml(existing, info)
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
    print(f"名称={info['name']}")
    if not args.print:
        # 生成后立即用档案加载器校验，结构问题当场暴露
        try:
            load_mystics(force=True)
            print()
            print("档案校验通过 ✓")
        except Exception as error:  # noqa: BLE001 — 校验失败原样报告
            print()
            print(f"档案校验失败：{error}")


if __name__ == "__main__":
    main()
