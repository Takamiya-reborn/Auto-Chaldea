# 异步 ADB 操作：连接调用阻塞在 QThreadPool 线程里，
# 取代旧 ConnectDialog 的 processEvents() 阻塞 hack。

import socket
import subprocess

from PySide6.QtCore import QObject, QRunnable, Signal, Slot

from auto_chaldea.utils.adb_device import connect_to_device
from auto_chaldea.utils.paths import ADB_PATH
from auto_chaldea.utils.process import hidden_window_kwargs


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


# 常见模拟器的 ADB TCP 端口（探活候选，Windows 本机回环连接极快）：
# Android 模拟器标准段 emulator-5554 ↔ adb 5555（实例步进 2）、
# 夜神 62001 起、MuMu 老版 7555 / 12 代 16384 起（实例步进 32）、
# 逍遥 21503。BlueStacks / 雷电落在标准段
COMMON_ADB_PORTS = (
    5555,
    5557,
    5559,
    5561,
    5563,
    5565,
    5575,
    62001,
    62025,
    62026,
    7555,
    16384,
    16416,
    16448,
    16480,
    21503,
)

# 单端口 TCP 探活超时（秒）：本机回环未监听立即拒绝，超时只兜假死
_SCAN_TIMEOUT = 0.1


class _DeviceScanSignals(QObject):
    # 参数：扫描到的设备列表 [{port: int, name: str}, ...]，按端口升序
    finished = Signal(list)


# 异步扫描模拟器设备（连接窗口下拉框候选）：adb server 已知设备 +
# 常见端口探活补连，逐台查设备名显示。查名必须先连上 adb，因此
# 探活命中即 adb connect——最终连接本来就是这条命令，预先连上无副作用
class DeviceScanWorker(QRunnable):
    def __init__(self):
        super().__init__()
        self.signals = _DeviceScanSignals()

    @Slot()
    def run(self):
        known = self._known_devices()
        devices = dict(known)
        probed = []
        for port in COMMON_ADB_PORTS:
            serial = f"127.0.0.1:{port}"
            if serial in devices:
                continue
            if not _port_open(port):
                continue
            probed.append(port)
            if self._adb_connect(port):
                devices[serial] = port

        result = []
        seen_ports = set()
        seen_names = set()
        for serial, port in sorted(devices.items(), key=lambda item: item[1]):
            # emulator-5554 与 127.0.0.1:5555 是同一台设备的两种 serial，
            # 按端口去重
            if port in seen_ports:
                continue
            seen_ports.add(port)
            # 同一台模拟器可能同时监听多个 adb 端口（如 MuMu 5555 + 16384），
            # 同名只留端口最小的第一个
            name = self._device_name(serial)
            if name:
                if name in seen_names:
                    continue
                seen_names.add(name)
            elif serial in known:
                # adb devices 确认过的设备名查不到也给通用名，不丢设备
                name = f"ADB {serial}"
            else:
                # 探活误报的假端口（连上 adb 却查不到任何信息）
                continue
            result.append({"port": port, "name": name})
        print(f"[scan] known={list(known)} probed={probed} result={result}")
        self.signals.finished.emit(result)

    # adb devices 里 adb server 已知的在线设备：serial → adb TCP 端口。
    # 127.0.0.1:PORT 直取；emulator-5554 换算成 adb 端口（console + 1）
    def _known_devices(self):
        try:
            result = subprocess.run(
                [str(ADB_PATH), "devices"],
                check=False,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=5,
                **hidden_window_kwargs(),
            )
        except (OSError, subprocess.TimeoutExpired):
            return {}
        devices = {}
        for line in (result.stdout or "").splitlines():
            parts = line.split()
            if len(parts) < 2 or parts[1] != "device":
                continue
            address = parts[0]
            if address.startswith("127.0.0.1:"):
                try:
                    devices[address] = int(address.split(":", 1)[1])
                except ValueError:
                    pass
            elif address.startswith("emulator-"):
                try:
                    devices[address] = int(address.rsplit("-", 1)[1]) + 1
                except ValueError:
                    pass
        return devices

    # adb connect：设备注册进 adb server。输出含 connected 才算成功
    def _adb_connect(self, port):
        try:
            result = subprocess.run(
                [str(ADB_PATH), "connect", f"127.0.0.1:{port}"],
                check=False,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=5,
                **hidden_window_kwargs(),
            )
        except (OSError, subprocess.TimeoutExpired):
            return False
        return "connected" in (result.stdout or "").lower()

    # 设备显示名：优先 marketing 名（如 Galaxy S22 Ultra），退回型号
    def _device_name(self, serial):
        market = self._getprop(serial, "ro.product.marketname")
        if market:
            return market
        return self._getprop(serial, "ro.product.model")

    # 单个系统属性（getprop）；连不上或无输出返回空串
    def _getprop(self, serial, prop):
        try:
            result = subprocess.run(
                [str(ADB_PATH), "-s", serial, "shell", "getprop", prop],
                check=False,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=10,
                **hidden_window_kwargs(),
            )
        except (OSError, subprocess.TimeoutExpired):
            return ""
        return (result.stdout or "").strip()


# 本机 TCP 端口是否可连接（模拟器 ADB 监听即开）
def _port_open(port):
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.settimeout(_SCAN_TIMEOUT)
        return sock.connect_ex(("127.0.0.1", int(port))) == 0


__all__ = ["ConnectWorker", "DeviceScanWorker"]
