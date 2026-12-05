# 后台任务执行线程，支持暂停、继续和停止

import threading
import time

from PySide6.QtCore import QThread, Signal

from auto_chaldea.core.graph_runner import execute_graph
from auto_chaldea.utils.adb_device import DeviceDisconnectedError, connect_to_device
from auto_chaldea.utils.paths import ADB_PATH, TEMPLATE_DIR


# 在独立线程中顺序执行任务步骤，通过 pause / resume / stop 从主线程
# 控制；所有信号排队投递到主线程，可安全更新界面。
# 周回轮数由注入的 store（RunStateStore）驱动：进入图前消耗一次开启
# 第 1 轮，图内连续出击命中继续消耗并开启后续轮；store 剩余为 0 时停
class TaskWorker(QThread):
    node_step = Signal(str, int, str)  # 参数：节点名、子步骤序号、状态
    skip_consumed = Signal()  # 一次"下一步"请求已被执行端消费（跳过生效）
    # 图等待点被跳步推进：status=advanced/ignored、被跳过节点渲染的行列表、
    # 落点行（-1 = 无渲染映射或忽略时无行）
    skip_advanced = Signal(str, object, int)
    log_message = Signal(str)
    device_disconnected = Signal()
    finished_run = Signal(bool)  # 参数：任务是否完整跑完（未被停止）

    def __init__(self, task, port=None, store=None, row_map=None, parent=None):
        super().__init__(parent)
        self._task = task
        self._port = port
        self._store = store
        # 跳步按渲染行推进的映射：UI 侧 task_step_view 的 node_rows
        # （节点名 → 表格行列表），透传给 execute_graph
        self._row_map = row_map
        self._resume_event = threading.Event()
        self._resume_event.set()
        self._stop_requested = threading.Event()
        self._skip_requested = threading.Event()
        self._is_paused = False

    # ---- 线程控制 ----

    def pause(self):
        if self.isRunning() and not self._is_paused:
            self._is_paused = True
            self._resume_event.clear()

    def resume(self):
        if self.isRunning() and self._is_paused:
            self._is_paused = False
            self._resume_event.set()

    def stop(self):
        self._stop_requested.set()
        self._resume_event.set()  # 唤醒暂停中的线程以便退出

    # 请求跳过当前正在等待识别的步骤
    def skip_step(self):
        if self.isRunning():
            self._skip_requested.set()

    # 跳过谓词：读取即消费，一次"下一步"只跳过一次等待，
    # 避免标志残留导致后续所有等待被连续跳过、级联终止任务
    def _consume_skip(self):
        if self._skip_requested.is_set():
            self._skip_requested.clear()
            # 消费即生效（路由推进或跳过子步骤），通知界面刷新状态栏
            self.skip_consumed.emit()
            return True
        return False

    @property
    def is_paused(self):
        return self._is_paused

    # ---- 内部辅助 ----

    # 暂停期间阻塞，直到恢复或请求停止
    def _wait_while_paused(self):
        while not self._resume_event.wait(0.1):
            if self._stop_requested.is_set():
                return

    # 可被暂停 / 停止 / 跳过打断的等待，用作 execute_step 的 sleep_fn
    def _interruptible_sleep(self, seconds):
        deadline = time.monotonic() + seconds
        while True:
            self._wait_while_paused()
            if self._stop_requested.is_set() or self._skip_requested.is_set():
                return
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                return
            time.sleep(min(0.1, remaining))

    # ---- 线程主体 ----

    # 节点图任务执行：while remaining > 0 驱动——每次进入图前消耗一次
    # 开启新一轮，图内连续出击命中可在同一轮图执行里继续开启后续轮；
    # 节点进度通过信号投递到界面。
    # end_reason：图内体力不足弹窗节点（不允许用苹果时）命中后写入状态仓
    # 正常收束本次图执行——回退连续出击消耗的那次剩余轮数（该轮并未真正
    # 开始），上报实际完成轮数后结束整个任务
    def _run_graph(self, device):
        completed = True
        try:
            while not self._stop_requested.is_set() and self._store.remaining > 0:
                # 清掉上一轮可能残留的提前结束原因
                self._store.set("end_reason", None)
                # 本轮开始：消耗一次剩余次数，run_started 随之发出。
                # 轮间残留的跳步请求经 _consume_skip 正常回报消费——
                # 静默 clear 会让界面的跳步防抖按钮永远等不到复位
                self._store.decrement("remaining")
                self._consume_skip()
                self._wait_while_paused()
                if self._stop_requested.is_set():
                    break

                # 子步骤进度回调：转发为界面信号，由详情页映射到表格行高亮
                def progress(node, position, status):
                    self.node_step.emit(node, position, status)

                # 跳步落点回报：落点行 None 归一为 -1（Qt 信号整型参数不带 None）
                def skip_report(status, skipped_rows, landed_row):
                    self.skip_advanced.emit(
                        status,
                        skipped_rows or [],
                        -1 if landed_row is None else landed_row,
                    )

                result = execute_graph(
                    self._task,
                    adb_path=ADB_PATH,
                    template_dir=TEMPLATE_DIR,
                    device=device,
                    sleep_fn=self._interruptible_sleep,
                    should_stop=self._stop_requested.is_set,
                    should_skip=self._consume_skip,
                    store=self._store,
                    progress=progress,
                    row_map=self._row_map,
                    skip_report=skip_report,
                )
                end_reason = self._store.get("end_reason")
                if end_reason:
                    # 开启新一轮时已消耗一次剩余，但该轮因体力不足并未开始：
                    # 回退这次消耗，实际完成轮数 = total - remaining
                    self._store.set("remaining", self._store.remaining + 1)
                    finished_runs = self._store.total - self._store.remaining
                    self.log_message.emit(
                        f"{end_reason}，实际完成 {finished_runs} 轮，任务结束。"
                    )
                    break
                if result is False:
                    self.log_message.emit(
                        f"第 {self._store.current_run} 轮执行未走完任务图"
                        f"（等待超时或步骤失败），任务终止。"
                    )
                    completed = False
                    break
            self.finished_run.emit(completed and not self._stop_requested.is_set())
        except DeviceDisconnectedError as error:
            self.log_message.emit(f"模拟器已断开：{error}")
            self.device_disconnected.emit()
            self.finished_run.emit(False)
        except Exception as error:  # noqa: BLE001 - 后台线程需要兜底并回报界面
            self.log_message.emit(f"任务异常终止：{error}")
            self.finished_run.emit(False)

    def run(self):
        try:
            if self._port:
                self.log_message.emit(f"正在连接设备 127.0.0.1:{self._port} …")
                if not connect_to_device(self._port, adb_path=ADB_PATH):
                    self.log_message.emit("模拟器已断开，请重新连接。")
                    self.device_disconnected.emit()
                    self.finished_run.emit(False)
                    return
                self.log_message.emit("设备连接成功。")

            device = f"127.0.0.1:{self._port}" if self._port else None
            if not self._task.get("nodes"):
                self.log_message.emit("任务缺少 'nodes'，不是节点图任务，无法执行。")
                self.finished_run.emit(False)
                return
            self._run_graph(device)
        except DeviceDisconnectedError as error:
            self.log_message.emit(f"模拟器已断开：{error}")
            self.device_disconnected.emit()
            self.finished_run.emit(False)
        except Exception as error:  # noqa: BLE001 - 后台线程需要兜底并回报界面
            self.log_message.emit(f"任务异常终止：{error}")
            self.finished_run.emit(False)
