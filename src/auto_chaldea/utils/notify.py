# Windows 系统通知：PowerShell WinRT toast，免第三方依赖。
# 脚本经 -EncodedCommand（UTF-16LE base64）传入，绕开控制台 GBK 编码
# 对中文参数的破坏；通知是提醒不是关键路径，失败静默

import base64
import subprocess

from auto_chaldea.utils.process import hidden_window_kwargs

_APP_ID = "Auto-Chaldea"


def windows_notify(title, message):
    # PowerShell 单引号串仅 ' 需转义（双写）；CreateTextNode 输出时
    # 自动做 XML 转义
    def ps_quote(text):
        return str(text).replace("'", "''")

    script = (
        "[Windows.UI.Notifications.ToastNotificationManager,"
        " Windows.UI.Notifications, ContentType = WindowsRuntime] > $null;"
        "$t = [Windows.UI.Notifications.ToastNotificationManager]"
        "::GetTemplateContent("
        "[Windows.UI.Notifications.ToastTemplateType]::ToastText02);"
        "$x = $t.GetElementsByTagName('text');"
        f"$x.Item(0).AppendChild($t.CreateTextNode('{ps_quote(title)}')) > $null;"
        f"$x.Item(1).AppendChild($t.CreateTextNode('{ps_quote(message)}')) > $null;"
        "$toast = [Windows.UI.Notifications.ToastNotification]::new($t);"
        "[Windows.UI.Notifications.ToastNotificationManager]"
        f"::CreateToastNotifier('{_APP_ID}').Show($toast)"
    )
    encoded = base64.b64encode(script.encode("utf-16-le")).decode("ascii")
    try:
        subprocess.run(
            ["powershell", "-NoProfile", "-EncodedCommand", encoded],
            timeout=15,
            check=False,
            **hidden_window_kwargs(),
        )
    except (OSError, subprocess.TimeoutExpired):
        pass


__all__ = ["windows_notify"]
