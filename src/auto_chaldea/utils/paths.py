import sys
from pathlib import Path

SOURCE_ROOT = Path(__file__).resolve().parents[3]
EXECUTABLE_ROOT = Path(sys.executable).resolve().parent
REPO_ROOT = EXECUTABLE_ROOT if (EXECUTABLE_ROOT / "assets").is_dir() else SOURCE_ROOT
# 包内资源随包定位（源码跑 src/auto_chaldea，冻结包跑 dist/auto_chaldea），
# 不依赖 assets 目录存在
AUTO_CHALDEA_DIR = Path(__file__).resolve().parents[1]
QML_DIR = AUTO_CHALDEA_DIR / "ui" / "qml"
ASSETS_DIR = REPO_ROOT / "assets"
ADB_PATH = ASSETS_DIR / "platform-tools" / "adb.exe"
TEMPLATE_DIR = ASSETS_DIR / "template"
QML_CONNECT = QML_DIR / "connect_window.qml"
QML_MAIN = QML_DIR / "main.qml"
DATA_DIR = REPO_ROOT / "data"
SERVANT_DIR = DATA_DIR / "servants"
MYSTIC_DIR = DATA_DIR / "mystics"
TASK_DIR = DATA_DIR / "quests"
# 写法参考样例（flow / repeat），不作为任务参与扫描
TASK_TEMPLATE_NAMES = ("template-flow.yaml", "template-repeat.yaml")


__all__ = [
    "ADB_PATH",
    "ASSETS_DIR",
    "AUTO_CHALDEA_DIR",
    "DATA_DIR",
    "MYSTIC_DIR",
    "QML_CONNECT",
    "QML_DIR",
    "QML_MAIN",
    "REPO_ROOT",
    "SERVANT_DIR",
    "TASK_DIR",
    "TASK_TEMPLATE_NAMES",
    "TEMPLATE_DIR",
]
