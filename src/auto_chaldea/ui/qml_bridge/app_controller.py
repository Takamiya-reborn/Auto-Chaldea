# QML 桥接控制器：App 门面对象，QML 只与 App.* 交互。
# 由旧 Widgets 版（views/ + main_window.py，已移除）逐行移植而来；
# runtime 三件套（state / worker / device_monitor）原样复用。

import subprocess
import sys
from pathlib import Path

from PySide6.QtCore import Property, QObject, QThreadPool, QUrl, Signal, Slot
from PySide6.QtGui import QDesktopServices, QImage

from auto_chaldea.core.task_loader import load_task_file
from auto_chaldea.core.task_schema import task_step_view
from auto_chaldea.ui.common.theme import FGO
from auto_chaldea.ui.qml_bridge.connect_worker import ConnectWorker, DeviceScanWorker
from auto_chaldea.ui.qml_bridge.models import (
    StepTableModel,
    TaskTreeModel,
    TemplateTreeModel,
)
from auto_chaldea.ui.runtime.device_monitor import DeviceMonitor
from auto_chaldea.ui.runtime.state import RunStateStore
from auto_chaldea.ui.runtime.worker import TaskWorker
from auto_chaldea.utils.adb_device import (
    DeviceDisconnectedError,
    disconnect_device,
    get_size,
)
from auto_chaldea.utils.paths import ADB_PATH, TASK_DIR, TEMPLATE_DIR


# 在文件管理器中打开目录（card_tree.open_directory 的移植）
def _open_directory(path):
    QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))


# 在资源管理器中选中文件；非 Windows 退化为打开所在目录
# （card_tree.reveal_file 的移植）
def _reveal_file(path):
    if sys.platform == "win32":
        # explorer 的 /select 参数不支持 list 形式的自动引号，需手工拼接
        subprocess.run(f'explorer /select,"{path}"', check=False)
    else:
        _open_directory(path.parent)


# support 字段 → 详情页文本：字符串或字符串列表，空值/非法类型返回空串隐藏
def _format_support(value):
    if isinstance(value, str) and value.strip():
        return f"助战：{value.strip()}"
    if (
        isinstance(value, list)
        and value
        and all(isinstance(item, str) and item.strip() for item in value)
    ):
        return "助战：" + " · ".join(item.strip() for item in value)
    return ""


class AppController(QObject):
    # 设备断开（监控发现 / 执行中发现 / 手动确认）：QML 重开连接对话框
    deviceDisconnected = Signal()
    # 请求弹出执行次数对话框（requestRun 校验通过后）
    runDialogRequested = Signal()
    # 异步连接结果 (ok, message)；QML 侧重置焦点等
    connectFinished = Signal(bool, str)
    # 模拟器扫描完成，QML 更新下拉框候选
    deviceListChanged = Signal()
    # 跳步请求已发出、尚未被执行端消费：跳步按钮防抖（QML 禁用绑定）
    skipPendingChanged = Signal()

    # ---- 属性变更信号 ----
    devicePortChanged = Signal()
    initialPortChanged = Signal()
    scanningChanged = Signal()
    connectStateChanged = Signal()
    connectMessageChanged = Signal()
    taskSelectedChanged = Signal()
    selectedTaskPathChanged = Signal()
    taskTitleChanged = Signal()
    taskDescChanged = Signal()
    taskTroopChanged = Signal()
    taskMysticChanged = Signal()
    taskSupportChanged = Signal()
    taskIsRepeatChanged = Signal()
    runningChanged = Signal()
    pausedChanged = Signal()
    runningRowChanged = Signal()
    statusTextChanged = Signal()
    statusColorChanged = Signal()
    runPrefixChanged = Signal()
    portTextChanged = Signal()
    lastTotalChanged = Signal()
    lastUseApplesChanged = Signal()
    templateSelectedChanged = Signal()
    templateNameChanged = Signal()
    templateInfoChanged = Signal()
    templateSourceChanged = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._task_model = TaskTreeModel(TASK_DIR, self)
        self._template_model = TemplateTreeModel(TEMPLATE_DIR, self)
        self._step_model = StepTableModel(self)

        # 周回轮数状态仓：界面与执行引擎共用（引擎在工作线程写入，
        # 信号排队投递到主线程）
        self._store = RunStateStore(self)
        self._store.run_started.connect(self._on_run_started)
        self._store.changed.connect(self._on_store_changed)

        self._task = None
        self._filename = ""
        self._worker = None
        # 节点子步骤 → 表格行号映射，执行进度高亮用
        self._step_rows = {}
        self._row_count = 0

        self._device_port = 0  # 0 = 未连接
        self._initial_port = 0  # 连接对话框预填（断开后重连沿用）
        self._device_monitor = None
        self._disconnecting = False

        # 连接窗口下拉框的模拟器端口候选
        self._device_list = []
        self._scanning = False

        self._connect_state = "idle"  # idle / connecting / ok / failed
        self._connect_message = ""

        self._task_selected = False
        self._selected_task_path = ""
        self._task_title = ""
        self._task_desc = ""
        self._task_troop = ""
        self._task_mystic = ""
        self._task_support = ""
        self._task_is_repeat = False

        self._running = False
        self._paused = False
        self._running_row = -1
        # 多节点共享的表格行（锚点行）：终态高亮不推进，防 running 拉回弹跳
        self._shared_rows = set()
        # 跳步防抖：点击置位，执行端消费（skip_consumed）后复位
        self._skip_pending = False

        self._status_text = "就绪"
        self._status_color = ""  # hex 字符串，空串 = 不画圆点
        self._port_text = ""

        self._last_total = 1
        self._last_use_apples = False

        self._template_selected = False
        self._template_name = ""
        self._template_info = ""
        self._template_source = ""

    # ---- 属性暴露 ----

    @Property(int, notify=devicePortChanged)
    def devicePort(self):
        return self._device_port

    @Property(int, notify=initialPortChanged)
    def initialPort(self):
        return self._initial_port

    # 连接窗口下拉框的模拟器端口候选
    @Property("QVariantList", notify=deviceListChanged)
    def deviceList(self):
        return self._device_list

    @Property(bool, notify=scanningChanged)
    def scanning(self):
        return self._scanning

    # 树空白处右键 → 在资源管理器中打开根目录
    @Property(str, constant=True)
    def taskRoot(self):
        return str(TASK_DIR)

    @Property(str, constant=True)
    def templateRoot(self):
        return str(TEMPLATE_DIR)

    @Property(str, notify=connectStateChanged)
    def connectState(self):
        return self._connect_state

    @Property(str, notify=connectMessageChanged)
    def connectMessage(self):
        return self._connect_message

    @Property("QVariant", constant=True)
    def taskModel(self):
        return self._task_model

    @Property("QVariant", constant=True)
    def templateModel(self):
        return self._template_model

    @Property("QVariant", constant=True)
    def stepModel(self):
        return self._step_model

    @Property(bool, notify=taskSelectedChanged)
    def taskSelected(self):
        return self._task_selected

    # 当前选中任务的绝对路径：QML 树用它在 currentRow 之外独立维护
    # 选中高亮（内置指针手势已关闭）
    @Property(str, notify=selectedTaskPathChanged)
    def selectedTaskPath(self):
        return self._selected_task_path

    @Property(str, notify=taskTitleChanged)
    def taskTitle(self):
        return self._task_title

    @Property(str, notify=taskDescChanged)
    def taskDesc(self):
        return self._task_desc

    @Property(str, notify=taskTroopChanged)
    def taskTroop(self):
        return self._task_troop

    @Property(str, notify=taskMysticChanged)
    def taskMystic(self):
        return self._task_mystic

    @Property(str, notify=taskSupportChanged)
    def taskSupport(self):
        return self._task_support

    # repeat 任务：体力/苹果概念不存在，执行次数弹窗隐藏苹果勾选
    @Property(bool, notify=taskIsRepeatChanged)
    def taskIsRepeat(self):
        return self._task_is_repeat

    @Property(bool, notify=runningChanged)
    def running(self):
        return self._running

    @Property(bool, notify=pausedChanged)
    def paused(self):
        return self._paused

    @Property(str, notify=pausedChanged)
    def pauseLabel(self):
        return "继续" if self._paused else "暂停"

    @Property(bool, notify=skipPendingChanged)
    def skipPending(self):
        return self._skip_pending

    @Property(int, notify=runningRowChanged)
    def runningRow(self):
        return self._running_row

    @Property(str, notify=statusTextChanged)
    def statusText(self):
        return self._status_text

    @Property(str, notify=statusColorChanged)
    def statusColor(self):
        return self._status_color

    # 会话进行中时附加「第 X/Y 轮」前缀（当前轮号由状态仓实时计算）
    @Property(str, notify=runPrefixChanged)
    def runPrefix(self):
        if self._store.total:
            return f"第 {self._store.current_run}/{self._store.total} 轮 · "
        return ""

    # 设备端口输入框（QML 双向绑定）
    @Property(str, notify=portTextChanged)
    def portText(self):
        return self._port_text

    @portText.setter
    def portText(self, value):
        text = str(value)
        if text != self._port_text:
            self._port_text = text
            self.portTextChanged.emit()

    @Property(int, notify=lastTotalChanged)
    def lastTotal(self):
        return self._last_total

    @Property(bool, notify=lastUseApplesChanged)
    def lastUseApples(self):
        return self._last_use_apples

    @Property(bool, notify=templateSelectedChanged)
    def templateSelected(self):
        return self._template_selected

    @Property(str, notify=templateNameChanged)
    def templateName(self):
        return self._template_name

    @Property(str, notify=templateInfoChanged)
    def templateInfo(self):
        return self._template_info

    @Property(str, notify=templateSourceChanged)
    def templateSource(self):
        return self._template_source

    # ---- 任务树 ----

    @Slot()
    def refreshTasks(self):
        self._task_model.rebuild()
        self.selectTask("", "")

    # 选中任务文件：懒加载 YAML；path 为空表示取消选择。
    # 切换前先终止后台线程，否则旧任务继续占用设备且其信号
    # 会写进新任务的表格
    @Slot(str, str)
    def selectTask(self, path, relpath=""):
        self._cancel_running_worker()
        self._store.clear_session()

        task = load_task_file(Path(path)) if path else None
        if task is None:
            self._task = None
            self._filename = ""
            self._step_rows = {}
            self._row_count = 0
            self._shared_rows = set()
            self._selected_task_path = ""
            self._task_troop = ""
            self._task_mystic = ""
            self._task_support = ""
            self._task_is_repeat = False
            self.selectedTaskPathChanged.emit()
            self._set_task_selected(False)
            return

        rows, node_rows = task_step_view(task)
        self._task = task
        self._filename = relpath
        self._step_rows = node_rows
        self._row_count = len(rows)
        # 多节点共享的行（flow 的准备/收尾锚点行）：终态后不做高亮推进，
        # 否则下一个共享节点的 running 会把高亮拉回来，来回弹跳
        row_owners = {}
        for owners in node_rows.values():
            for row in set(owners):
                row_owners.setdefault(row, 0)
                row_owners[row] += 1
        self._shared_rows = {
            row for row, count in row_owners.items() if count > 1
        }

        name = task.get("task_name") or task.get("name") or "未命名任务"
        self._task_title = name
        # 描述取 prerequisite / description（执行要求）；来源路径不再展示
        prerequisite = task.get("prerequisite") or task.get("description")
        self._task_desc = f"执行要求：{prerequisite}" if prerequisite else ""

        # 队伍按位次顺序渲染（troop 顺序即位次）；flow 展开保留 troop 键，
        # 手写 nodes 任务可能没有，留空隐藏
        troop = task.get("troop")
        if (
            isinstance(troop, list)
            and troop
            and all(isinstance(name, str) and name.strip() for name in troop)
        ):
            self._task_troop = "队伍：" + " · ".join(
                f"{position}号位{name.strip()}"
                for position, name in enumerate(troop, 1)
            )
        else:
            self._task_troop = ""

        # 礼装 / 助战：任务级可选项，指定才显示；flow 展开保留键值，
        # 手写 nodes 任务写了也能显示
        mystic = task.get("mystic")
        self._task_mystic = (
            f"礼装：{mystic.strip()}"
            if isinstance(mystic, str) and mystic.strip()
            else ""
        )
        self._task_support = _format_support(task.get("support"))
        self._task_is_repeat = task.get("_kind") == "repeat"

        self._selected_task_path = str(Path(path))
        self.selectedTaskPathChanged.emit()
        self._step_model.set_steps(rows)
        self._running_row = -1
        self.runningRowChanged.emit()
        self._set_status("就绪")
        self._set_task_selected(True)

    # 在文件管理器中定位树节点；空白处打开 fallbackDir
    @Slot(str, bool, str)
    def revealPath(self, path, is_dir, fallback_dir):
        if not path:
            _open_directory(Path(fallback_dir))
        elif is_dir:
            _open_directory(Path(path))
        else:
            _reveal_file(Path(path))

    # ---- 模板树 ----

    @Slot()
    def refreshTemplates(self):
        self._template_model.rebuild()
        self.selectTemplate("")

    @Slot(str)
    def selectTemplate(self, path):
        if not path:
            self._template_selected = False
            self._template_name = ""
            self._template_info = ""
            self._template_source = ""
            self.templateSelectedChanged.emit()
            self.templateNameChanged.emit()
            self.templateInfoChanged.emit()
            self.templateSourceChanged.emit()
            return
        file_path = Path(path)
        image = QImage(str(file_path))
        size_text = (
            f"{image.width()}×{image.height()}" if not image.isNull() else "未知尺寸"
        )
        self._template_name = file_path.stem
        self._template_info = f"{file_path} · {size_text}"
        self._template_source = QUrl.fromLocalFile(str(file_path)).toString()
        self._template_selected = True
        self.templateSelectedChanged.emit()
        self.templateNameChanged.emit()
        self.templateInfoChanged.emit()
        self.templateSourceChanged.emit()

    # ---- 任务执行（对照 task_detail.py） ----

    # 终止仍在执行的后台线程并把界面复位到非运行态；先断开 worker 的
    # 全部信号再停止，避免排队中的步骤事件在线程结束后仍投递到已切换
    # 的新表格
    def _cancel_running_worker(self):
        worker = self._worker
        if worker is None:
            return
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
        self._set_running(False)
        self._step_model.clear_running_row()

    def _set_running(self, running):
        if self._running != running:
            self._running = running
            self.runningChanged.emit()
        if not running and self._paused:
            # pauseLabel 与 paused 共用 pausedChanged 通知
            self._paused = False
            self.pausedChanged.emit()

    # 跳步防抖标志复位：消费 / 运行结束 / 设备断开三条路都会走
    def _set_skip_pending(self, pending):
        if self._skip_pending != pending:
            self._skip_pending = pending
            self.skipPendingChanged.emit()

    # 执行按钮：校验后请求弹出次数对话框（QML 弹窗，确认后回调
    # confirmRun）。模态 exec() 语义改为回调流，此处需复验可执行性
    @Slot()
    def requestRun(self):
        if self._worker is not None or self._task is None:
            return
        rows, _ = task_step_view(self._task)
        if len(rows) <= 2:
            # 只剩「准备」「收尾」锚点行：没有可执行的战斗子步骤
            self._set_status("任务没有可执行的步骤", FGO["attention"])
            return
        self._last_total = int(self._store.get("last_total") or 1)
        self._last_use_apples = bool(self._store.get("last_use_apples"))
        self.lastTotalChanged.emit()
        self.lastUseApplesChanged.emit()
        self.runDialogRequested.emit()

    # 次数对话框确认后启动 worker（对照 _start_run 的弹窗后段）
    @Slot(int, bool)
    def confirmRun(self, count, use_apples):
        if self._worker is not None or self._task is None:
            return
        rows, _ = task_step_view(self._task)
        if len(rows) <= 2:
            self._set_status("任务没有可执行的步骤", FGO["attention"])
            return

        port = self._port_text.strip()
        if port:
            try:
                port_value = int(port)
            except ValueError:
                port_value = 0
            if not 1 <= port_value <= 65535:
                self._set_status(
                    "设备端口必须是 1 到 65535 之间的整数",
                    FGO["attention"],
                )
                return

        # 运行期分辨率兜底：连接时已把关，但连接后仍可能改动模拟器分辨率
        device = f"127.0.0.1:{int(port)}" if port else None
        try:
            width, height = get_size(adb_path=ADB_PATH, device=device)
        except DeviceDisconnectedError as error:
            self._set_status(f"无法读取设备分辨率（{error}）", FGO["danger"])
            return
        if (width, height) != (1280, 720):
            self._set_status(
                f"分辨率 {width}×{height} 不支持，请调整为 1280×720",
                FGO["danger"],
            )
            return

        self._step_model.clear_results()
        self._store.begin_session(int(count))
        # 苹果策略写入状态仓：图内苹果点击节点 gate 于 use_apples，
        # 体力不足收束节点 gate 于 no_apples，两键互斥恒为 1/0
        self._store.set("use_apples", 1 if use_apples else 0)
        self._store.set("no_apples", 0 if use_apples else 1)
        # 记住勾选状态，下次弹窗沿用
        self._store.set("last_use_apples", use_apples)
        self._worker = TaskWorker(
            self._task,
            int(port) if port else None,
            store=self._store,
            row_map=self._step_rows,
            parent=self,
        )
        self._worker.node_step.connect(self._on_node_step)
        self._worker.skip_consumed.connect(self._on_skip_consumed)
        self._worker.skip_advanced.connect(self._on_skip_advanced)
        self._worker.device_disconnected.connect(self._on_device_disconnected)
        self._worker.log_message.connect(self._on_log_message)
        self._worker.finished_run.connect(self._on_finished)
        self._worker.start()

        self._set_running(True)
        self._set_status(f"运行中 · 共 {len(rows)} 个步骤", FGO["accent"])

    @Slot()
    def togglePause(self):
        worker = self._worker
        if worker is None:
            return
        if worker.is_paused:
            worker.resume()
            self._paused = False
            self._set_status("运行中", FGO["accent"])
        else:
            worker.pause()
            self._paused = True
            self._set_status("已暂停", FGO["attention"])
        self.pausedChanged.emit()

    @Slot()
    def stopRun(self):
        if self._worker is None:
            return
        self._worker.stop()
        self._set_status("正在停止…", FGO["attention"])

    @Slot()
    def skipStep(self):
        # 防抖：请求在执行端消费前按钮保持禁用（QML 绑定 skipPending），
        # 一次点击只推进一次；worker 不在运行时事件永远不会被消费，忽略
        if self._worker is None or self._skip_pending:
            return
        self._skip_pending = True
        self.skipPendingChanged.emit()
        self._worker.skip_step()
        self._set_status("正在跳过当前步骤…", FGO["attention"])

    # ---- worker 信号处理 ----

    def _on_log_message(self, message):
        self._set_status(message, FGO["gold_text"])

    # 跳过请求已被执行端消费（图已推进或子步骤已跳过）：解除按钮防抖，
    # 刷新状态栏——否则"正在跳过…"会一直停留到下一次状态变化
    def _on_skip_consumed(self):
        self._set_skip_pending(False)
        self._set_status("运行中", FGO["accent"])

    # 跳步落点回报：高亮移到落点行（机器人现在等的行），被跳过节点渲染的
    # 全部行写「已跳过」（多行节点如战斗宏整块作废）——反馈只在表格结果
    # 列，状态行不另发消息；已在终点候选集时无处可推，高亮不动
    def _on_skip_advanced(self, status, skipped_rows, landed_row):
        if status != "advanced":
            return
        last = self._step_model.rowCount()
        for row in skipped_rows:
            if 0 <= row < last:
                self._step_model.set_result(row, "已跳过", FGO["attention"])
        if 0 <= landed_row < last:
            self._running_row = landed_row
            self.runningRowChanged.emit()
            self._step_model.set_running_row(landed_row)

    # store 信号：新一轮周回开始——清空上一轮结果，避免旧状态覆盖堆积；
    # 高亮预置到「准备」锚点行，轮间空档（连续出击完成 → 选助战识别）
    # 也保持高亮，直到该行 running 事件补写「运行中」
    def _on_run_started(self, _run):
        self._step_model.clear_results()
        self._running_row = 0
        self.runningRowChanged.emit()
        self._step_model.set_running_row(0)
        self._set_status("运行中", FGO["accent"])

    # store 信号：任意键变更——仅刷新「第 X/Y 轮」前缀
    def _on_store_changed(self, _key, _value):
        self.runPrefixChanged.emit()

    # 图执行进度 → 表格行：节点子步骤按映射找到行，高亮运行中的行并
    # 写入结果列；无子步骤的节点（选助战、结算等）也回报锚点行进度。
    # 终态（执行完/超时/跳过/失败）写完结果列后立刻把高亮移交下一行：
    # 下一行的识别等待期也保持高亮，不留无高亮空档——该行识别命中时
    # running 事件补写「运行中」；跨节点回环时高亮会被下一行 running
    # 纠正到实际行。已是末行则直接撤高亮（随后收尾/结束信号接管）
    def _on_node_step(self, node, position, status):
        rows = self._step_rows.get(node)
        if not rows or not 0 <= position < len(rows):
            return
        row = rows[position]
        if status == "running":
            self._running_row = row
            self.runningRowChanged.emit()
            self._step_model.set_running_row(row)
            self._step_model.set_result(row, "运行中", FGO["gold_deep"])
            return
        if status == "timeout":
            self._step_model.set_result(row, "超时", FGO["timeout"])
        elif status == "skipped":
            self._step_model.set_result(row, "已跳过", FGO["attention"])
        elif status == "executed":
            self._step_model.set_result(row, "已执行", FGO["success"])
        else:
            self._step_model.set_result(row, "未匹配", FGO["danger"])
        # 终态后高亮移交下一行——仅当该行真正"走完"：同行还有本节点的
        # 后续步骤（_merge_prev 合并行），或行被多个节点共享（准备/收尾
        # 锚点行）时都不推进，否则下一个 running 事件把高亮拉回，来回弹跳
        if self._running_row == row and row not in rows[position + 1:]:
            if row not in self._shared_rows:
                self._advance_running_row(row)

    # 终态后高亮移交 row+1；越界（末行）则撤高亮。此时下一行尚未识别
    # 命中，只亮行不写结果列——「运行中」留给 running 事件写
    def _advance_running_row(self, row):
        nxt = row + 1
        if nxt < self._step_model.rowCount():
            self._running_row = nxt
            self.runningRowChanged.emit()
            self._step_model.set_running_row(nxt)
        else:
            self._running_row = -1
            self.runningRowChanged.emit()
            self._step_model.clear_running_row()

    def _on_device_disconnected(self):
        if self._device_port:
            self._handle_device_disconnected()

    def _on_finished(self, completed):
        if self._worker is not None:
            self._worker.wait()
            self._worker.deleteLater()
            self._worker = None

        self._set_running(False)
        self._set_skip_pending(False)
        self._running_row = -1
        self.runningRowChanged.emit()
        self._step_model.clear_running_row()
        if completed:
            if self._store.get("end_reason"):
                # 体力不足等提前结束的说明已由 worker 写入状态栏（前缀
                # 「第 X/Y 轮」的 X 在回退剩余轮数后即实际完成轮数），不覆盖
                pass
            else:
                self._set_status("已完成", FGO["success"])
        else:
            self._step_model.clear_results()
            self._set_status("已停止", FGO["danger"])

    # ---- 设备连接 ----

    # 异步扫描模拟器端口候选，重复触发直接忽略
    @Slot()
    def refreshDevices(self):
        if self._scanning:
            return
        self._scanning = True
        self.scanningChanged.emit()
        worker = DeviceScanWorker()
        worker.signals.finished.connect(self._on_devices_scanned)
        QThreadPool.globalInstance().start(worker)

    def _on_devices_scanned(self, ports):
        self._scanning = False
        self.scanningChanged.emit()
        # 列表没变就不发信号，避免 ComboBox 重置已选设备
        if self._device_list != list(ports):
            self._device_list = list(ports)
            self.deviceListChanged.emit()

    # 异步连接：阻塞调用发生在 QThreadPool 线程，取代旧
    # ConnectDialog 的 processEvents() 阻塞 hack
    @Slot(int)
    def tryConnect(self, port):
        if self._connect_state == "connecting":
            return
        if not 1 <= int(port) <= 65535:
            self._connect_state = "failed"
            self._connect_message = "端口必须是 1 到 65535 之间的整数"
            self.connectStateChanged.emit()
            self.connectMessageChanged.emit()
            return
        self._connect_state = "connecting"
        self._connect_message = ""
        self.connectStateChanged.emit()
        self.connectMessageChanged.emit()
        worker = ConnectWorker(int(port))
        worker.signals.finished.connect(self._on_connect_finished)
        QThreadPool.globalInstance().start(worker)

    def _on_connect_finished(self, port, ok, message, resolution=""):
        if ok:
            # 分辨率门槛：adb 连得上但分辨率不符同样按失败处理，警告留在
            # 连接窗，确认无误才放行进入主窗（读取失败不拦，交运行期兜底）
            if resolution and resolution != "1280×720":
                self._connect_state = "failed"
                self._connect_message = (
                    f"分辨率 {resolution} 不支持，请调整为 1280×720"
                )
                self.connectStateChanged.emit()
                self.connectMessageChanged.emit()
                self.connectFinished.emit(False, self._connect_message)
                return
            self._disconnecting = False
            self._device_port = port
            self._initial_port = port
            # 端口输入框记录已连接端口（对照 task_detail.set_device_port）
            self._port_text = str(port)
            self.portTextChanged.emit()
            self._connect_state = "ok"
            self._connect_message = ""
            self.devicePortChanged.emit()
            self.initialPortChanged.emit()
            self.connectStateChanged.emit()
            self.connectMessageChanged.emit()
            self._start_device_monitor(port)
            self.connectFinished.emit(True, "")
        else:
            self._connect_state = "failed"
            self._connect_message = message
            self.connectStateChanged.emit()
            self.connectMessageChanged.emit()
            self.connectFinished.emit(False, message)

    def _start_device_monitor(self, port):
        self._stop_device_monitor()
        self._device_monitor = DeviceMonitor(port, parent=self)
        self._device_monitor.disconnected.connect(self._handle_device_disconnected)
        self._device_monitor.start()

    def _stop_device_monitor(self):
        if self._device_monitor is None:
            return
        self._device_monitor.stop()
        self._device_monitor.wait()
        self._device_monitor = None

    # 手动断开（确认对话框通过后）与监控发现断开的统一入口
    @Slot()
    def requestDisconnect(self):
        self._handle_device_disconnected()

    def _handle_device_disconnected(self):
        if self._disconnecting or self._device_port == 0:
            return
        self._disconnecting = True
        self._stop_device_monitor()
        self._cancel_running_worker()
        self._set_skip_pending(False)
        self._device_port = 0
        self.devicePortChanged.emit()
        self._connect_state = "idle"
        self.connectStateChanged.emit()
        self._set_status("就绪")
        self.deviceDisconnected.emit()

    # 窗口关闭前停止后台任务并断开 ADB 连接（QML onClosing 调用）
    @Slot()
    def shutdown(self):
        worker = self._worker
        if worker is not None:
            worker.stop()
            worker.wait()
        self._stop_device_monitor()
        if self._device_port:
            try:
                disconnect_device(self._device_port)
            except (ValueError, OSError):
                pass

    # ---- 状态 ----

    def _set_status(self, text, color=None):
        self._status_text = text
        self._status_color = str(color) if color else ""
        self.statusTextChanged.emit()
        self.statusColorChanged.emit()

    def _set_task_selected(self, selected):
        self._task_selected = selected
        self.taskSelectedChanged.emit()
        self.taskTitleChanged.emit()
        self.taskDescChanged.emit()
        self.taskTroopChanged.emit()
        self.taskMysticChanged.emit()
        self.taskSupportChanged.emit()
        self.taskIsRepeatChanged.emit()


__all__ = ["AppController"]
