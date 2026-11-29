import sys
from pathlib import Path

SOURCE_ROOT = Path(__file__).resolve().parents[3]
EXECUTABLE_ROOT = Path(sys.executable).resolve().parent
REPO_ROOT = EXECUTABLE_ROOT if (EXECUTABLE_ROOT / "assets").is_dir() else SOURCE_ROOT
ASSETS_DIR = REPO_ROOT / "assets"
ADB_PATH = ASSETS_DIR / "platform-tools" / "adb.exe"
TEMPLATE_DIR = ASSETS_DIR / "template"
TASK_DIR = ASSETS_DIR / "task"
QSS_DIR = ASSETS_DIR / "qss"
APP_QSS = QSS_DIR / "app.qss"
QML_DIR = ASSETS_DIR / "qml"
QML_CONNECT = QML_DIR / "connect_window.qml"
QML_MAIN = QML_DIR / "main.qml"
DATA_DIR = REPO_ROOT / "data"
SERVANT_DIR = DATA_DIR / "servants"


__all__ = [
    "ADB_PATH",
    "APP_QSS",
    "ASSETS_DIR",
    "DATA_DIR",
    "QML_CONNECT",
    "QML_DIR",
    "QML_MAIN",
    "QSS_DIR",
    "REPO_ROOT",
    "SERVANT_DIR",
    "TASK_DIR",
    "TEMPLATE_DIR",
]
