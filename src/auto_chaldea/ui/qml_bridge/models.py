# QML 桥接数据模型：任务树 / 模板树（QAbstractItemModel 供 TreeView）
# 与步骤表（QAbstractListModel 供 TableView）。
# 约定：跨 QML 边界只传字符串（Path 对象不能进 QML）。

from pathlib import Path

from PySide6.QtCore import (
    Property,
    QAbstractItemModel,
    QAbstractListModel,
    QModelIndex,
    Qt,
    QUrl,
    Signal,
)
from PySide6.QtGui import QImage

_ROLE_BASE = int(Qt.UserRole) + 1


# ---- 树节点 ----


class _Node:
    __slots__ = (
        "children",
        "image_path",
        "kind",
        "name",
        "parent",
        "path",
        "relpath",
        "tooltip",
    )

    def __init__(self, kind, name, path, relpath, tooltip, image_path="", parent=None):
        self.kind = kind  # root / dir / task / template
        self.name = name
        self.path = path  # 绝对路径字符串；目录节点非空，根节点为空
        self.relpath = relpath  # 相对根目录、去扩展名（仅文件节点）
        self.tooltip = tooltip
        self.image_path = image_path  # file:/// URL（仅模板文件节点）
        self.children = []
        self.parent = parent


# ---- 任务树：data/task 下的目录与 YAML 文件 ----


class TaskTreeModel(QAbstractItemModel):
    # roles 与 TemplateTreeModel 完全一致，QML 侧 delegate 通用
    _ROLES = {
        _ROLE_BASE + 0: b"name",
        _ROLE_BASE + 1: b"kind",
        _ROLE_BASE + 2: b"path",
        _ROLE_BASE + 3: b"relpath",
        _ROLE_BASE + 4: b"imagePath",
        _ROLE_BASE + 5: b"tooltip",
    }

    def __init__(self, root_dir, parent=None):
        super().__init__(parent)
        self._root_dir = Path(root_dir)
        self._root = _Node("root", "", "", "", "")
        self.rebuild()

    # 重新扫描任务目录构建整棵树；任务内容在选中时按需加载
    def rebuild(self):
        self.beginResetModel()
        self._root.children = []
        self._fill(self._root, self._root_dir)
        self.endResetModel()

    # 递归填充目录内容，不读取 YAML 文件（与旧 TaskPanel.refresh_tasks 一致）
    def _fill(self, parent_node, dir_path):
        if not dir_path.exists():
            return
        entries = sorted(
            dir_path.iterdir(), key=lambda path: (path.is_file(), path.name)
        )
        for path in entries:
            if path.is_dir():
                node = _Node("dir", path.name, str(path), "", "", parent=parent_node)
                parent_node.children.append(node)
                self._fill(node, path)
            elif path.suffix.lower() in (".yaml", ".yml"):
                relpath = path.relative_to(self._root_dir).with_suffix("").as_posix()
                node = _Node(
                    "task", path.stem, str(path), relpath, path.name, parent=parent_node
                )
                parent_node.children.append(node)

    # ---- QAbstractItemModel 必需实现 ----

    def roleNames(self):
        return dict(self._ROLES)

    def columnCount(self, parent=None):
        return 1

    def rowCount(self, parent=QModelIndex()):
        if not parent.isValid():
            return len(self._root.children)
        node = parent.internalPointer()
        return len(node.children) if node is not None else 0

    def hasChildren(self, parent=QModelIndex()):
        if not parent.isValid():
            return bool(self._root.children)
        node = parent.internalPointer()
        return bool(node.children) if node is not None else False

    def index(self, row, column, parent=QModelIndex()):
        if not parent.isValid():
            node = self._root
        else:
            node = parent.internalPointer()
        if node is None or not 0 <= row < len(node.children):
            return QModelIndex()
        return self.createIndex(row, column, node.children[row])

    def parent(self, child=QModelIndex()):
        if not child.isValid():
            return QModelIndex()
        node = child.internalPointer()
        grand = node.parent if node is not None else None
        if grand is None or grand is self._root:
            return QModelIndex()
        row = grand.parent.children.index(grand)
        return self.createIndex(row, 0, grand)

    def data(self, index, role=Qt.DisplayRole):
        node = index.internalPointer() if index.isValid() else None
        if node is None:
            return None
        if role == Qt.DisplayRole:
            return node.name
        offset = role - _ROLE_BASE
        if offset == 0:
            return node.name
        if offset == 1:
            return node.kind
        if offset == 2:
            return node.path
        if offset == 3:
            return node.relpath
        if offset == 4:
            return node.image_path
        if offset == 5:
            return node.tooltip
        return None


# ---- 模板树：assets/template 下的目录与 PNG 图像 ----


class TemplateTreeModel(QAbstractItemModel):
    # roles 与 TaskTreeModel 完全一致，QML 侧 delegate 通用
    _ROLES = {
        _ROLE_BASE + 0: b"name",
        _ROLE_BASE + 1: b"kind",
        _ROLE_BASE + 2: b"path",
        _ROLE_BASE + 3: b"relpath",
        _ROLE_BASE + 4: b"imagePath",
        _ROLE_BASE + 5: b"tooltip",
    }

    def __init__(self, root_dir, parent=None):
        super().__init__(parent)
        self._root_dir = Path(root_dir)
        self._root = _Node("root", "", "", "", "")
        self.rebuild()

    # 重新扫描模板目录构建整棵树；图像尺寸在扫描时读出供 tooltip 使用
    def rebuild(self):
        self.beginResetModel()
        self._root.children = []
        self._fill(self._root, self._root_dir)
        self.endResetModel()

    def _fill(self, parent_node, dir_path):
        if not dir_path.exists():
            return
        entries = sorted(
            dir_path.iterdir(), key=lambda path: (path.is_file(), path.name)
        )
        for path in entries:
            if path.is_dir():
                node = _Node("dir", path.name, str(path), "", "", parent=parent_node)
                parent_node.children.append(node)
                self._fill(node, path)
            elif path.suffix.lower() == ".png":
                # 与旧 TemplatesPanel 一致：为 tooltip 读一次图像尺寸
                image = QImage(str(path))
                size_text = (
                    f"{image.width()}×{image.height()}"
                    if not image.isNull()
                    else "未知尺寸"
                )
                node = _Node(
                    "template",
                    path.stem,
                    str(path),
                    "",
                    f"{path}\n{size_text}",
                    QUrl.fromLocalFile(str(path)).toString(),
                    parent_node,
                )
                parent_node.children.append(node)

    def roleNames(self):
        return dict(self._ROLES)

    def columnCount(self, parent=None):
        return 1

    def rowCount(self, parent=QModelIndex()):
        if not parent.isValid():
            return len(self._root.children)
        node = parent.internalPointer()
        return len(node.children) if node is not None else 0

    def hasChildren(self, parent=QModelIndex()):
        if not parent.isValid():
            return bool(self._root.children)
        node = parent.internalPointer()
        return bool(node.children) if node is not None else False

    def index(self, row, column, parent=QModelIndex()):
        if not parent.isValid():
            node = self._root
        else:
            node = parent.internalPointer()
        if node is None or not 0 <= row < len(node.children):
            return QModelIndex()
        return self.createIndex(row, column, node.children[row])

    def parent(self, child=QModelIndex()):
        if not child.isValid():
            return QModelIndex()
        node = child.internalPointer()
        grand = node.parent if node is not None else None
        if grand is None or grand is self._root:
            return QModelIndex()
        row = grand.parent.children.index(grand)
        return self.createIndex(row, 0, grand)

    def data(self, index, role=Qt.DisplayRole):
        node = index.internalPointer() if index.isValid() else None
        if node is None:
            return None
        if role == Qt.DisplayRole:
            return node.name
        offset = role - _ROLE_BASE
        if offset == 0:
            return node.name
        if offset == 1:
            return node.kind
        if offset == 2:
            return node.path
        if offset == 3:
            return node.relpath
        if offset == 4:
            return node.image_path
        if offset == 5:
            return node.tooltip
        return None


# ---- 步骤表：任务详情页的 6 列步骤列表 ----
# 行数据来自 task_schema.task_step_view（keys: template/index/region/mode），
# 结果列与运行高亮由控制器在收到 worker 信号后写入。


class StepTableModel(QAbstractListModel):
    _ROLES = {
        _ROLE_BASE + 0: b"num",
        _ROLE_BASE + 1: b"stepName",
        _ROLE_BASE + 2: b"indexText",
        _ROLE_BASE + 3: b"region",
        _ROLE_BASE + 4: b"mode",
        _ROLE_BASE + 5: b"resultText",
        _ROLE_BASE + 6: b"resultColor",
        _ROLE_BASE + 7: b"running",
    }

    def __init__(self, parent=None):
        super().__init__(parent)
        self._rows = []

    def roleNames(self):
        return dict(self._ROLES)

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self._rows)

    def data(self, index, role=Qt.DisplayRole):
        row = index.row()
        if not index.isValid() or not 0 <= row < len(self._rows):
            return None
        item = self._rows[row]
        offset = role - _ROLE_BASE
        if role == Qt.DisplayRole:
            return item["stepName"]
        if offset == 0:
            return item["num"]
        if offset == 1:
            return item["stepName"]
        if offset == 2:
            return item["indexText"]
        if offset == 3:
            return item["region"]
        if offset == 4:
            return item["mode"]
        if offset == 5:
            return item["resultText"]
        if offset == 6:
            return item["resultColor"]
        if offset == 7:
            return item["running"]
        return None

    # 整表重建（切换任务时）；rows 为 task_step_view 的行 dict 列表。
    # 区域默认「全屏」、点击步骤显示「点击」、结果列初始「—」，均对照
    # 旧 TaskStepTable.set_steps
    def set_steps(self, rows):
        self.beginResetModel()
        self._rows = []
        for index, row in enumerate(rows):
            region = row.get("region") or "全屏"
            # 命名坐标点解析出的固定点击步骤没有识别模式，显示为"点击"
            mode = "点击" if "click" in row else (row.get("mode") or "single")
            self._rows.append(
                {
                    "num": index + 1,
                    "stepName": str(row.get("template", "")),
                    "indexText": str(row.get("index", 0)),
                    "region": str(region),
                    "mode": str(mode),
                    "resultText": "—",
                    "resultColor": "#8a97b5",  # 奶油底上的弱化藏青
                    "running": False,
                }
            )
        self.endResetModel()
        self.countChanged.emit()

    def setData(self, index, value, role=Qt.EditRole):  # - Qt 命名
        return False  # 表格仅由 Python 侧写入

    # ---- 控制器专用写入接口 ----

    def _touch(self, row):
        top = self.index(row, 0)
        self.dataChanged.emit(top, top)

    def set_result(self, row, text, color):
        if not 0 <= row < len(self._rows):
            return
        self._rows[row]["resultText"] = text
        self._rows[row]["resultColor"] = color
        self._touch(row)

    def set_running_row(self, row):
        old = next((i for i, item in enumerate(self._rows) if item["running"]), None)
        for index, item in enumerate(self._rows):
            item["running"] = index == row
        if old is not None:
            self._touch(old)
        self._touch(row)
        self.runningRowChanged.emit()

    def clear_running_row(self):
        for index, item in enumerate(self._rows):
            if item["running"]:
                item["running"] = False
                self._touch(index)
        self.runningRowChanged.emit()

    # 当前执行行（0 基，-1 = 无）。QML 读它做底部衔接带的同色处理
    runningRowChanged = Signal()

    @Property(int, notify=runningRowChanged)
    def runningRow(self):
        return next((i for i, item in enumerate(self._rows) if item["running"]), -1)

    def clear_results(self):
        for index, item in enumerate(self._rows):
            if item["running"]:
                item["running"] = False
                self._touch(index)
            if item["resultText"] != "—" or item["resultColor"] != "#8a97b5":
                item["resultText"] = "—"
                item["resultColor"] = "#8a97b5"
                self._touch(index)

    # 行数只读属性：QML 衔接带用它算底缘行号。rowCount 是 Q_INVOKABLE
    # 方法，QML 绑定里不带括号读到的是函数引用，Math.min 一掺就是 NaN，
    # int 属性把 NaN 钳成 0——底缘行号恒 0，衔接带跟着错色
    countChanged = Signal()

    @Property(int, notify=countChanged)
    def count(self):
        return len(self._rows)
