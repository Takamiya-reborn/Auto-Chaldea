# 批处理队列：多个队列组（batch），每组编排多个任务条目，串行后台执行。
# 设备唯一：同一时刻至多一个组在跑，其余组待命；单项失败或被手动停止
# → 该组整个停止（任务间可能有前后置依赖），其余组不受影响。
# 执行与选中解耦：worker 与状态仓独立于 AppController 的直连执行，
# 切换任务 / 刷新树 / 浏览模板不影响调度。

import re
from dataclasses import dataclass
from pathlib import Path

from PySide6.QtCore import (
    Property,
    QAbstractListModel,
    QModelIndex,
    QObject,
    Qt,
    Signal,
    Slot,
)

from auto_chaldea.core.task_loader import load_task_file
from auto_chaldea.ui.common.theme import FGO
from auto_chaldea.ui.runtime.state import RunStateStore
from auto_chaldea.ui.runtime.worker import TaskWorker

_ROLE_BASE = int(Qt.UserRole) + 1

# 条目状态 → 状态文案 / 配色（statusColor 空串 = 不画圆点）
STATUS_TEXT = {
    "pending": "等待中",
    "running": "运行中",
    "done": "已完成",
    "stopped": "已停止",
    "failed": "失败",
}
STATUS_COLOR = {
    "pending": FGO["muted"],
    "running": FGO["gold_deep"],
    "done": FGO["success"],
    "stopped": FGO["attention"],
    "failed": FGO["danger"],
}

# 「清除已完成」只收走跑完的条目；已停止/失败是未完成的现场，
# 留给用户确认或逐行删除
CLEARABLE_STATUS = "done"


@dataclass
class QueueItem:
    task_path: str  # 绝对路径，轮到执行时重新加载 YAML
    name: str
    count: int
    use_apples: bool
    status: str = "pending"
    end_note: str = ""  # 失败 / 提前结束原因，追加在状态文案后
    progress_text: str = ""  # 运行中的「第 X/Y 轮」


def _item_config(item):
    config = f"{item.count} 轮"
    return f"{config} · 用苹果" if item.use_apples else config


# ---- 条目表：单个队列组的任务条目列表 ----


class QueueItemModel(QAbstractListModel):
    _ROLES = {
        _ROLE_BASE + 0: b"name",
        _ROLE_BASE + 1: b"config",
        _ROLE_BASE + 2: b"status",
        _ROLE_BASE + 3: b"statusText",
        _ROLE_BASE + 4: b"statusColor",
        _ROLE_BASE + 5: b"progressText",
        _ROLE_BASE + 6: b"isRunning",
        _ROLE_BASE + 7: b"canRemove",
    }

    def __init__(self, items, parent=None):
        super().__init__(parent)
        self._items = items  # 与 QueueBatch 共享同一列表

    def roleNames(self):
        return dict(self._ROLES)

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self._items)

    def data(self, index, role=Qt.DisplayRole):
        row = index.row()
        if not index.isValid() or not 0 <= row < len(self._items):
            return None
        item = self._items[row]
        offset = role - _ROLE_BASE
        if role == Qt.DisplayRole:
            return item.name
        if offset == 0:
            return item.name
        if offset == 1:
            return _item_config(item)
        if offset == 2:
            return item.status
        if offset == 3:
            text = STATUS_TEXT.get(item.status, item.status)
            return f"{text} · {item.end_note}" if item.end_note else text
        if offset == 4:
            return STATUS_COLOR.get(item.status, "")
        if offset == 5:
            return item.progress_text
        if offset == 6:
            return item.status == "running"
        # 运行中条目锁定，其余可移除
        if offset == 7:
            return item.status != "running"
        return None

    # ---- 控制器专用写入接口 ----

    def _touch(self, row):
        top = self.index(row, 0)
        self.dataChanged.emit(top, top)

    def append_item(self, item):
        row = len(self._items)
        self.beginInsertRows(QModelIndex(), row, row)
        self._items.append(item)
        self.endInsertRows()

    def remove_row(self, row):
        if not 0 <= row < len(self._items):
            return
        self.beginRemoveRows(QModelIndex(), row, row)
        del self._items[row]
        self.endRemoveRows()

    # 相邻单行移动；Qt move 的目的行按「插在该行之前」语义，下移时 +2
    def move_row(self, row, delta):
        if not 0 <= row < len(self._items):
            return False
        new_row = row + delta
        if not 0 <= new_row < len(self._items):
            return False
        dest = new_row + 1 if delta > 0 else new_row
        if not self.beginMoveRows(QModelIndex(), row, row, QModelIndex(), dest):
            return False
        self._items.insert(new_row, self._items.pop(row))
        self.endMoveRows()
        return True

    # 任意位移动（拖拽落点）：dest 为最终落位（0 基）
    def move_row_to(self, row, dest):
        n = len(self._items)
        if not 0 <= row < n or not 0 <= dest < n or row == dest:
            return False
        # Qt move 的目的行按「插在该行之前」语义，下移时 +1
        model_dest = dest + 1 if dest > row else dest
        if not self.beginMoveRows(QModelIndex(), row, row, QModelIndex(), model_dest):
            return False
        self._items.insert(dest, self._items.pop(row))
        self.endMoveRows()
        return True

    # 首个等待项行号（拖拽落点钳制用）；无等待项返回行数
    @Slot(result=int)
    def firstPendingRow(self):
        for row, item in enumerate(self._items):
            if item.status == "pending":
                return row
        return len(self._items)

    # 行内容变化通知
    def update_row(self, row):
        if 0 <= row < len(self._items):
            self._touch(row)

    def clear_finished(self):
        rows = [
            row
            for row, item in enumerate(self._items)
            if item.status == CLEARABLE_STATUS
        ]
        for offset, row in enumerate(rows):
            row -= offset  # 从头删时前面已删掉的行数补偿
            self.beginRemoveRows(QModelIndex(), row, row)
            del self._items[row]
            self.endRemoveRows()


# ---- 队列组 ----


class QueueBatch:
    def __init__(self, name, parent=None):
        self.name = name
        self.items = []
        self.model = QueueItemModel(self.items, parent)


# ---- 队列组列表（左侧栏）----


class BatchListModel(QAbstractListModel):
    _ROLES = {
        _ROLE_BASE + 0: b"name",
        _ROLE_BASE + 1: b"summary",
        _ROLE_BASE + 2: b"busy",
    }

    def __init__(self, controller, parent=None):
        super().__init__(parent)
        self._controller = controller

    def roleNames(self):
        return dict(self._ROLES)

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self._controller._batches)

    def data(self, index, role=Qt.DisplayRole):
        row = index.row()
        batches = self._controller._batches
        if not index.isValid() or not 0 <= row < len(batches):
            return None
        batch = batches[row]
        offset = role - _ROLE_BASE
        if role == Qt.DisplayRole:
            return batch.name
        if offset == 0:
            return batch.name
        if offset == 1:
            total = len(batch.items)
            done = sum(1 for item in batch.items if item.status == "done")
            summary = f"已完成 {done}/{total}" if total else "暂无任务"
            return (
                f"运行中 · {summary}" if self._controller._active is batch else summary
            )
        if offset == 2:
            return self._controller._active is batch
        return None

    # ---- 控制器专用写入接口 ----

    def _touch(self, row):
        top = self.index(row, 0)
        self.dataChanged.emit(top, top)

    def update_row(self, row):
        if 0 <= row < len(self._controller._batches):
            self._touch(row)

    def refresh(self):
        if self._controller._batches:
            self.dataChanged.emit(
                self.index(0, 0),
                self.index(len(self._controller._batches) - 1, 0),
            )


# ---- 队列控制器 ----


class QueueController(QObject):
    busyChanged = Signal()
    pausedChanged = Signal()
    skipPendingChanged = Signal()
    # 运行轮次变化：AppController 借此刷新「第 X/Y 轮」前缀
    progressChanged = Signal()
    selectedChanged = Signal()
    # 选中组的等待项有无变化（「开始」按钮可用性）
    hasPendingChanged = Signal()
    # 组列表增删（QML 刷新删除按钮可见性等）
    batchListChanged = Signal()
    # 入队写入弹窗默认值（沿用上次次数/苹果勾选）
    dialogDefaultsChanged = Signal()
    # 运行中发现设备断开：交 AppController 复用断线流程
    deviceDisconnected = Signal()

    def __init__(self, app, parent=None):
        super().__init__(parent)
        self._app = app
        self._batches = []
        self._batch_model = BatchListModel(self, self)
        self._selected = 0  # 当前选中的组（「加入队列」的落点）
        self._active = None  # 正在执行的组；None = 空闲
        self._store = RunStateStore(self)
        self._store.run_started.connect(self._on_run_started)
        self._store.changed.connect(self._on_store_changed)
        self._worker = None
        self._port = None
        self._paused = False
        self._skip_pending = False
        self._busy = False
        # 默认建名为 default 的组，保证「加入队列」有落点
        self._create_batch("default")

    # ---- 属性暴露 ----

    @Property("QVariant", constant=True)
    def model(self):
        return self._batch_model

    @Property(bool, notify=busyChanged)
    def busy(self):
        return self._busy

    @Property(bool, notify=pausedChanged)
    def paused(self):
        return self._paused

    @Property(str, notify=pausedChanged)
    def pauseLabel(self):
        return "继续" if self._paused else "暂停"

    @Property(bool, notify=skipPendingChanged)
    def skipPending(self):
        return self._skip_pending

    @Property(int, notify=selectedChanged)
    def selected(self):
        return self._selected

    @Property(str, notify=selectedChanged)
    def selectedName(self):
        batch = self._selected_batch()
        return batch.name if batch else ""

    # 选中组摘要（详情区头部）：hasPendingChanged 覆盖选中切换与条目
    # 增删改两个时机，摘要随之刷新
    @Property(str, notify=hasPendingChanged)
    def selectedSummary(self):
        batch = self._selected_batch()
        if batch is None:
            return ""
        total = len(batch.items)
        done = sum(1 for item in batch.items if item.status == "done")
        summary = f"已完成 {done}/{total}" if total else "暂无任务"
        return f"运行中 · {summary}" if self._active is batch else summary

    # 选中组的条目表（右栏 ListView 的 model）
    @Property("QVariant", notify=selectedChanged)
    def selectedItems(self):
        batch = self._selected_batch()
        return batch.model if batch else None

    # 选中组是否还有等待项（「开始」按钮条件之一）
    @Property(bool, notify=hasPendingChanged)
    def hasPending(self):
        batch = self._selected_batch()
        return bool(batch) and any(item.status == "pending" for item in batch.items)

    @Property(int, notify=batchListChanged)
    def batchCount(self):
        return len(self._batches)

    # 加入队列弹窗的默认值：沿用上次入队的次数与苹果勾选
    @Property(int, notify=dialogDefaultsChanged)
    def lastTotal(self):
        return int(self._store.get("last_total") or 1)

    @Property(bool, notify=dialogDefaultsChanged)
    def lastUseApples(self):
        return bool(self._store.get("last_use_apples"))

    # 运行中的轮次前缀（StatusLabel 经 AppController.runPrefix 借用）
    @Property(str, notify=progressChanged)
    def runPrefix(self):
        if self._store.total:
            return f"第 {self._store.current_run}/{self._store.total} 轮 · "
        return ""

    # ---- 队列组管理 ----

    def _selected_batch(self):
        if 0 <= self._selected < len(self._batches):
            return self._batches[self._selected]
        return None

    @Slot()
    def addBatch(self):
        # 名字取现有「队列 N」的最大 N + 1，删除后不重号
        numbers = []
        for batch in self._batches:
            match = re.fullmatch(r"队列 (\d+)", batch.name)
            if match:
                numbers.append(int(match.group(1)))
        self._create_batch(f"队列 {max(numbers, default=0) + 1}")

    # 建组 + 挂条目变更监听 + 选中新组；启动时的 default 组也走这里
    def _create_batch(self, name):
        batch = QueueBatch(name, parent=self)
        for signal in (
            batch.model.rowsInserted,
            batch.model.rowsRemoved,
            batch.model.rowsMoved,
            batch.model.dataChanged,
            batch.model.modelReset,
        ):
            signal.connect(lambda *_, b=batch: self._on_batch_items_changed(b))

        self._batch_model.beginResetModel()
        self._batches.append(batch)
        self._batch_model.endResetModel()
        self._selected = len(self._batches) - 1
        self.selectedChanged.emit()
        self.hasPendingChanged.emit()
        self.batchListChanged.emit()

    @Slot(int)
    def selectBatch(self, index):
        if not 0 <= index < len(self._batches) or index == self._selected:
            return
        self._selected = index
        self.selectedChanged.emit()
        self.hasPendingChanged.emit()

    @Slot(int)
    def removeBatch(self, index):
        if not 0 <= index < len(self._batches):
            return
        # default 是兜底落点组，永不可删；运行中的组不可删
        if self._batches[index].name == "default":
            return
        if self._batches[index] is self._active:
            return
        self._batch_model.beginResetModel()
        del self._batches[index]
        self._batch_model.endResetModel()
        if self._selected >= len(self._batches):
            self._selected = len(self._batches) - 1
        self.selectedChanged.emit()
        self.hasPendingChanged.emit()
        self.batchListChanged.emit()

    # ---- 条目管理（选中组）----

    def enqueue(self, task_path, name, count, use_apples):
        batch = self._selected_batch()
        if batch is None:
            return
        batch.model.append_item(
            QueueItem(
                task_path=str(task_path),
                name=name,
                count=int(count),
                use_apples=bool(use_apples),
            )
        )
        # 记住本次入队配置，下次弹窗沿用
        self._store.set("last_total", int(count))
        self._store.set("last_use_apples", bool(use_apples))
        self.dialogDefaultsChanged.emit()

    @Slot(int)
    def removeItem(self, row):
        batch = self._selected_batch()
        if batch is None or not 0 <= row < len(batch.items):
            return
        if batch.items[row].status == "running":
            return
        batch.model.remove_row(row)

    @Slot(int, int)
    def moveItem(self, row, delta):
        batch = self._selected_batch()
        if batch is None or delta not in (-1, 1):
            return
        if not 0 <= row < len(batch.items):
            return
        # 移动仅限相邻等待项之间（运行中/已结束条目位置不动）
        if batch.items[row].status != "pending":
            return
        if not 0 <= row + delta < len(batch.items):
            return
        if batch.items[row + delta].status != "pending":
            return
        batch.model.move_row(row, delta)

    @Slot(int, int)
    def moveItemTo(self, row, to):
        # 拖拽落点：row 移到 to；两端及途径行必须全为等待项
        # （运行中/已结束条目位置不动，前后置顺序不被拖乱）
        batch = self._selected_batch()
        if batch is None:
            return
        n = len(batch.items)
        if not 0 <= row < n or not 0 <= to < n or row == to:
            return
        if batch.items[row].status != "pending":
            return
        lo, hi = sorted((row, to))
        if any(batch.items[i].status != "pending" for i in range(lo, hi + 1)):
            return
        batch.model.move_row_to(row, to)

    @Slot()
    def clearFinished(self):
        batch = self._selected_batch()
        if batch is None:
            return
        batch.model.clear_finished()

    # 组内条目增删改 → 刷新左侧摘要行 + hasPending
    def _on_batch_items_changed(self, batch):
        if batch in self._batches:
            self._batch_model.update_row(self._batches.index(batch))
        self.hasPendingChanged.emit()

    # ---- 执行控制 ----

    @Slot()
    def start(self):
        if self._worker is not None:
            return
        batch = self._selected_batch()
        if batch is None or not any(item.status == "pending" for item in batch.items):
            return
        port = self._app.devicePort
        if not port:
            self._app.queueStatus("未连接设备，无法启动队列", FGO["danger"])
            return
        self._port = int(port)
        self._active = batch
        self._set_busy(True)
        self._advance()

    @Slot()
    def togglePause(self):
        worker = self._worker
        if worker is None:
            return
        if worker.is_paused:
            worker.resume()
            self._set_paused(False)
            self._app.queueStatus("运行中", FGO["accent"])
        else:
            worker.pause()
            self._set_paused(True)
            self._app.queueStatus("已暂停", FGO["attention"])
        self.pausedChanged.emit()

    @Slot()
    def skipStep(self):
        # 防抖：请求在执行端消费前保持置位（对照 AppController.skipStep）
        if self._worker is None or self._skip_pending:
            return
        self._set_skip_pending(True)
        self._worker.skip_step()
        self._app.queueStatus("正在跳过当前步骤…", FGO["attention"])

    @Slot()
    def stopCurrent(self):
        # 停当前条目 = 停整个组（前后置依赖，不跳过后续项）
        if self._worker is None:
            return
        self._worker.stop()
        self._app.queueStatus("正在停止队列…", FGO["attention"])

    @Slot()
    def shutdown(self):
        # 窗口关闭 / 设备断开的静默清场：不发状态、不发信号
        self._teardown_worker()
        if self._active is not None:
            row = next(
                (
                    row
                    for row, item in enumerate(self._active.items)
                    if item.status == "running"
                ),
                None,
            )
            if row is not None:
                item = self._active.items[row]
                item.status = "stopped"
                item.progress_text = ""
                self._active.model.update_row(row)
        self._active = None
        self._set_busy(False)
        self._set_paused(False)
        self._set_skip_pending(False)
        self._store.clear_session()

    # ---- 执行推进 ----

    def _advance(self):
        batch = self._active
        row = next(
            (row for row, item in enumerate(batch.items) if item.status == "pending"),
            None,
        )
        if row is None:
            self._finish(f"队列「{batch.name}」已完成", FGO["success"])
            return
        item = batch.items[row]
        task = load_task_file(Path(item.task_path))
        if task is None:
            item.status = "failed"
            item.end_note = "任务文件无法加载"
            batch.model.update_row(row)
            self._finish(
                f"「{item.name}」无法加载，队列「{batch.name}」已停止",
                FGO["danger"],
            )
            return
        item.status = "running"
        item.progress_text = ""
        batch.model.update_row(row)

        self._store.begin_session(item.count)
        # 苹果策略写入状态仓：图内苹果点击节点 gate 于 use_apples，
        # 体力不足收束节点 gate 于 no_apples，两键互斥恒为 1/0
        self._store.set("use_apples", 1 if item.use_apples else 0)
        self._store.set("no_apples", 0 if item.use_apples else 1)

        worker = TaskWorker(
            task,
            port=self._port,
            store=self._store,
            row_map=None,
            parent=self,
        )
        worker.log_message.connect(self._on_log_message)
        worker.skip_consumed.connect(self._on_skip_consumed)
        worker.device_disconnected.connect(self._on_device_disconnected)
        worker.finished_run.connect(self._on_finished)
        self._worker = worker
        worker.start()
        self._app.queueStatus(
            f"运行中 · {item.name}（{row + 1}/{len(batch.items)}）",
            FGO["accent"],
        )

    def _teardown_worker(self):
        worker = self._worker
        if worker is None:
            return
        # 先断全部信号再停止：排队中的事件不再投递（对照
        # AppController._cancel_running_worker）
        for signal in (
            worker.node_step,
            worker.skip_consumed,
            worker.skip_advanced,
            worker.device_disconnected,
            worker.log_message,
            worker.finished_run,
        ):
            signal.disconnect()
        worker.stop()
        worker.wait()
        worker.deleteLater()
        self._worker = None

    # 整组结束（完成 / 失败 / 手动停止）的统一收尾
    def _finish(self, message, color):
        self._teardown_worker()
        self._active = None
        self._set_busy(False)
        self._set_paused(False)
        self._set_skip_pending(False)
        self._store.clear_session()
        self._app.queueStatus(message, color)

    # ---- worker 信号处理 ----

    # worker 信号统一守卫：queued 事件在线程结束后仍可能延迟投递，
    # 旧 worker 的事件若在新 worker 启动后到达会误停新任务——
    # 只处理当前 worker 发出的信号
    def _from_current_worker(self):
        return self.sender() is self._worker

    def _on_log_message(self, message):
        if not self._from_current_worker():
            return
        self._app.queueStatus(message, FGO["gold_text"])

    def _on_skip_consumed(self):
        if not self._from_current_worker():
            return
        self._set_skip_pending(False)
        self._app.queueStatus("运行中", FGO["accent"])

    def _on_device_disconnected(self):
        # 断线即整组停止：静默清场后交 AppController 复用断线流程
        if not self._from_current_worker():
            return
        self.shutdown()
        self.deviceDisconnected.emit()

    def _on_finished(self, completed):
        if not self._from_current_worker():
            return
        self._teardown_worker()
        self._set_paused(False)
        self._set_skip_pending(False)
        batch = self._active
        if batch is None:
            return
        row = next(
            (row for row, item in enumerate(batch.items) if item.status == "running"),
            None,
        )
        item = batch.items[row] if row is not None else None
        if item is not None:
            item.status = "done" if completed else "stopped"
            # 提前结束原因（如体力不足）只在完成态附注；停止即用户主动
            item.end_note = (self._store.get("end_reason") or "") if completed else ""
            item.progress_text = ""
            batch.model.update_row(row)
        self._store.clear_session()
        if completed:
            self._advance()
        else:
            self._finish(
                f"队列「{batch.name}」已停止：{item.name} 未完成"
                if item is not None
                else f"队列「{batch.name}」已停止",
                FGO["attention"],
            )

    # ---- store 信号 ----

    def _on_run_started(self, _run):
        self.progressChanged.emit()

    def _on_store_changed(self, key, _value):
        if key != "remaining" or self._active is None:
            return
        row = next(
            (
                row
                for row, item in enumerate(self._active.items)
                if item.status == "running"
            ),
            None,
        )
        if row is None:
            return
        # 首轮进入图前 current_run = 0，留空等待 run_started 补写
        current = self._store.current_run
        self._active.items[row].progress_text = (
            f"第 {current}/{self._store.total} 轮" if current > 0 else ""
        )
        self._active.model.update_row(row)
        self.progressChanged.emit()

    # ---- 内部置位 ----

    def _set_busy(self, busy):
        if self._busy != busy:
            self._busy = busy
            self.busyChanged.emit()
            self._batch_model.refresh()

    def _set_paused(self, paused):
        if self._paused != paused:
            self._paused = paused
            self.pausedChanged.emit()

    def _set_skip_pending(self, pending):
        if self._skip_pending != pending:
            self._skip_pending = pending
            self.skipPendingChanged.emit()


__all__ = ["QueueController"]
