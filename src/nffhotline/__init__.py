from nffhotline.core.task_executor import (
    execute_step,
    expand_named_steps,
    resolve_steps,
)
from nffhotline.core.task_loader import load_tasks
from nffhotline.utils.adb_device import connect_to_device
from nffhotline.utils.paths import (
    ADB_PATH,
    ASSETS_DIR,
    REPO_ROOT,
    TASK_DIR,
    TEMPLATE_DIR,
)


def main():
    # 延迟导入：import nffhotline 本身不拉起 Qt
    from nffhotline.ui import main as gui_main

    return gui_main()


__all__ = [
    "ADB_PATH",
    "ASSETS_DIR",
    "REPO_ROOT",
    "TASK_DIR",
    "TEMPLATE_DIR",
    "connect_to_device",
    "execute_step",
    "expand_named_steps",
    "load_tasks",
    "main",
    "resolve_steps",
]
