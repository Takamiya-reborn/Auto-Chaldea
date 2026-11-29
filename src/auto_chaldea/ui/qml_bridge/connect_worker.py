# 异步 ADB 连接：连接调用阻塞在 QThreadPool 线程里，
# 取代旧 ConnectDialog 的 processEvents() 阻塞 hack。

from PySide6.QtCore import QObject, QRunnable, Signal, Slot

from auto_chaldea.utils.adb_device import connect_to_device
from auto_chaldea.utils.paths import ADB_PATH


class _ConnectSignals(QObject):
    # 参数：端口号、是否成功、失败信息（成功时为空）
    finished = Signal(int, bool, str)


class ConnectWorker(QRunnable):
    def __init__(self, port):
        super().__init__()
        self.port = int(port)
        self.signals = _ConnectSignals()

    @Slot()
    def run(self):
        try:
            ok = connect_to_device(self.port, adb_path=ADB_PATH)
            message = "" if ok else "连接失败，请确认模拟器已启动并允许 ADB 调试"
        except Exception as error:  # noqa: BLE001 - 连接出错必须可以重试
            ok = False
            message = f"连接出错：{error}"
        self.signals.finished.emit(self.port, ok, message)


__all__ = ["ConnectWorker"]
