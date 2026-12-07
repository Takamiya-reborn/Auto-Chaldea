# 礼装档案：data/mystics/<名称>.yaml
# 为任务 mystic 字段提供「礼装引用（名称/昵称）→ 模板路径」的解析；
# 模板图位于 assets/template/礼装池/，图片名由档案 模板 字段登记
# （null = 待截图，引用到才报错）。解析只查档案数据，不扫描模板目录；
# 档案与图的对账由 scripts/data/mystic.py check 负责。
# 档案由 scripts/data/mystic.py 从 Mooncell「御主装备」页面生成

from pathlib import Path

import yaml

from auto_chaldea.core.servants import normalize_name
from auto_chaldea.utils.paths import MYSTIC_DIR, TEMPLATE_DIR

# 礼装池目录（模板图所在）；与 MYSTIC_DIR 解耦——档案在 data、图在 assets
MYSTIC_TEMPLATE_DIR = TEMPLATE_DIR / "礼装池"

_DB = None


class Mystic:
    # 单份档案：名称必填，昵称可选（任务 mystic 字段两种引用都支持），
    # 模板 = 礼装池图片名（null 待截图）
    def __init__(self, data, path):
        self.path = Path(path)
        self.name = str(data.get("名称") or "").strip()
        if not self.name:
            raise ValueError(f"{path}: 缺少 名称 字段")
        aliases = data.get("昵称") or []
        if isinstance(aliases, str):
            aliases = [aliases]
        self.aliases = [str(alias).strip() for alias in aliases if str(alias).strip()]
        self.template = data.get("模板")
        if self.template is None:
            return
        if not isinstance(self.template, str) or not self.template.strip():
            raise ValueError(
                f"{path}: 模板 须为礼装池图片名或 null（待截图），got {self.template!r}"
            )
        self.template = self.template.strip()

    def keys(self):
        return [self.name, *self.aliases]

    def __iter__(self):
        # 迭代即遍历引用键（名称 + 昵称），MysticDB 直接 for key in mystic
        return iter(self.keys())

    def template_path(self):
        # 模板字段 → 礼装池模板路径；未登记返回 None
        return f"礼装池/{self.template}" if self.template else None


class MysticDB:
    # 名称 + 昵称 → 档案；键冲突即失败（引用歧义在加载期暴露）
    def __init__(self, mystics):
        self._by_key = {}
        for mystic in mystics:
            for key in mystic:
                normalized = normalize_name(key)
                if not normalized:
                    continue
                existing = self._by_key.get(normalized)
                if existing is not None and existing is not mystic:
                    raise ValueError(
                        f"礼装键 {key!r} 同时出现在 {existing.path.name} 与 "
                        f"{mystic.path.name}，请改用不同昵称"
                    )
                self._by_key[normalized] = mystic

    def resolve(self, name):
        return self._by_key.get(normalize_name(name))

    def registered_keys(self):
        return sorted(self._by_key)


def load_mystics(force=False):
    # 加载并缓存全部档案；force=True 用于档案修改后的强制重载。
    # 目录不存在视为空库（礼装引用报错提示建档），与从者档案的强校验不同
    global _DB
    if _DB is None or force:
        mystics = []
        if MYSTIC_DIR.exists():
            for path in sorted(MYSTIC_DIR.glob("*.yaml")):
                data = yaml.safe_load(path.read_text(encoding="utf-8"))
                if not isinstance(data, dict):
                    raise ValueError(f"{path}: 档案须为映射")
                mystics.append(Mystic(data, path))
        _DB = MysticDB(mystics)
    return _DB


def resolve_mystic(ref):
    # 礼装引用 → {"name": 名称, "template": 礼装池模板路径}
    # 只查档案数据不扫模板目录：未登记报建档提示，模板 null 报待截图
    # （对账由 scripts/data/mystic.py check 负责，与从者档案 resolve 同风格）
    db = load_mystics()
    mystic = db.resolve(ref)
    if mystic is None:
        raise ValueError(
            f"mystic 引用 {ref!r}：未登记的礼装，"
            f"请用 scripts/data/mystic.py 建档（data/mystics/）；"
            f"已登记：{db.registered_keys()}"
        )
    if mystic.template is None:
        raise ValueError(
            f"mystic 引用 {ref!r}：{mystic.name} 的礼装模板未登记"
            f"（{mystic.path.name} 模板: null），"
            f"请截图放 {MYSTIC_TEMPLATE_DIR.name}/<图片名>.png 后填入档案"
        )
    return {"name": mystic.name, "template": mystic.template_path()}
