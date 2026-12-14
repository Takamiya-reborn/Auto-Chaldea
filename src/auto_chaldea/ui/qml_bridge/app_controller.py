# QML 桥接控制器：App 门面对象，QML 只与 App.* 交互。
# 由旧 Widgets 版（views/ + main_window.py，已移除）逐行移植而来。
# 调度单位是队列：任务详情页只做静态展示与入队，执行统一走队列
# （queue_controller 持有 worker 与状态仓）；本类保留设备连接、
# 任务/模板浏览与状态栏。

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
from auto_chaldea.ui.qml_bridge.queue_controller import QueueController
from auto_chaldea.ui.runtime.device_monitor import DeviceMonitor
from auto_chaldea.utils.adb_device import disconnect_device
from auto_chaldea.utils.paths import TASK_DIR, TEMPLATE_DIR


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
    # 请求弹出加入队列对话框（requestEnqueue 校验通过后）
    enqueueDialogRequested = Signal()
    # 异步连接结果 (ok, message)；QML 侧重置焦点等
    connectFinished = Signal(bool, str)
    # 模拟器扫描完成，QML 更新下拉框候选
    deviceListChanged = Signal()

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
    statusTextChanged = Signal()
    statusColorChanged = Signal()
    runPrefixChanged = Signal()
    portTextChanged = Signal()
    templateSelectedChanged = Signal()
    templateNameChanged = Signal()
    templateInfoChanged = Signal()
    templateSourceChanged = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._task_model = TaskTreeModel(TASK_DIR, self)
        self._template_model = TemplateTreeModel(TEMPLATE_DIR, self)
        self._step_model = StepTableModel(self)

        # 批处理队列：唯一执行入口（worker 与状态仓都在其中）；
        # 轮次前缀借用 runPrefix 展示，断线时随主流程停队
        self._queue = QueueController(self, self)
        self._queue.deviceDisconnected.connect(self._handle_device_disconnected)
        self._queue.busyChanged.connect(self.runPrefixChanged.emit)
        self._queue.progressChanged.connect(self.runPrefixChanged.emit)

        self._task = None
        self._filename = ""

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

        self._status_text = "就绪"
        self._status_color = ""  # hex 字符串，空串 = 不画圆点
        self._port_text = ""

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

    # 批处理队列控制器（QueueDetailView / 加入队列入口经它操作）
    @Property("QVariant", constant=True)
    def queue(self):
        return self._queue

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

    # repeat 任务：体力/苹果概念不存在，加入队列弹窗隐藏苹果勾选
    @Property(bool, notify=taskIsRepeatChanged)
    def taskIsRepeat(self):
        return self._task_is_repeat

    @Property(str, notify=statusTextChanged)
    def statusText(self):
        return self._status_text

    @Property(str, notify=statusColorChanged)
    def statusColor(self):
        return self._status_color

    # 队列执行中时附加「第 X/Y 轮」前缀（当前轮号由队列状态仓实时计算）
    @Property(str, notify=runPrefixChanged)
    def runPrefix(self):
        return self._queue.runPrefix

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
    # 任务是静态资源，选中/切换不影响后台队列调度
    @Slot(str, str)
    def selectTask(self, path, relpath=""):
        task = load_task_file(Path(path)) if path else None
        if task is None:
            self._task = None
            self._filename = ""
            self._selected_task_path = ""
            self._task_troop = ""
            self._task_mystic = ""
            self._task_support = ""
            self._task_is_repeat = False
            self.selectedTaskPathChanged.emit()
            self._set_task_selected(False)
            return

        rows, _ = task_step_view(task)
        self._task = task
        self._filename = relpath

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
        # 队列执行中不覆盖状态栏（选中切换不能抹掉队列进度提示）
        if not self._queue.busy:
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

    # ---- 加入队列 ----

    @Slot()
    def requestEnqueue(self):
        # 入队不占设备，队列忙时也允许；仅要求已选中任务
        if self._task is None:
            return
        self.enqueueDialogRequested.emit()

    @Slot(int, bool)
    def confirmEnqueue(self, count, use_apples):
        task = self._task
        if task is None:
            return
        rows, _ = task_step_view(task)
        if len(rows) <= 2:
            self._set_status("任务没有可执行的步骤", FGO["attention"])
            return
        # repeat 任务没有体力概念，勾选框隐藏但状态可能残留上次勾选
        if self._task_is_repeat:
            use_apples = False
        name = task.get("task_name") or task.get("name") or "未命名任务"
        self._queue.enqueue(
            self._selected_task_path, name, int(count), bool(use_apples)
        )
        self._set_status(
            f"已加入{self._queue.selectedName}：{name} × {count}",
            FGO["gold_text"],
        )

    # 队列运行期状态路由：QueueController 把日志/进度写进主状态栏
    @Slot(str, str)
    def queueStatus(self, text, color):
        self._set_status(text, color or None)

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
                self._connect_message = f"分辨率 {resolution} 不支持，请调整为 1280×720"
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
        self._queue.shutdown()
        self._device_port = 0
        self.devicePortChanged.emit()
        self._connect_state = "idle"
        self.connectStateChanged.emit()
        self._set_status("就绪")
        self.deviceDisconnected.emit()

    # 窗口关闭前停止队列并断开 ADB 连接（QML onClosing 调用）
    @Slot()
    def shutdown(self):
        self._queue.shutdown()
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
