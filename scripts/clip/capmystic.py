import argparse
import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path

import cv2
import numpy as np

# scap 在 scripts/ 下，clip/ 里的脚本直接跑 import 不到，补上父目录
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scap import find_single_tcp_device, parse_port

# 编队画面左下角的御主装备按钮（圆形礼装图标）：BOX = 裁剪框的左上角
# 坐标 (x, y)，BOX_SIZE = 框宽高，1280x720 基准
BOX = (11, 638)
BOX_SIZE = (79, 79)
SCREEN_SIZE = (1280, 720)


def imread_unicode(path):
    return cv2.imdecode(np.fromfile(path, dtype=np.uint8), cv2.IMREAD_COLOR)


def imwrite_unicode(path, image):
    ok, buf = cv2.imencode(path.suffix, image)
    if ok:
        buf.tofile(path)
    return ok


def connect_device(adb, port):
    device = f"127.0.0.1:{port}" if port else find_single_tcp_device(adb)
    if device is None:
        return None
    result = subprocess.run(
        [str(adb), "connect", device],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    output = f"{result.stdout}\n{result.stderr}".lower()
    if result.returncode != 0 or "connected to" not in output:
        print(f"无法连接 ADB 设备：{device}")
        print((result.stdout or result.stderr).strip())
        return None
    return device


def capture_screenshot(adb, device):
    result = subprocess.run(
        [str(adb), "-s", device, "exec-out", "screencap", "-p"],
        capture_output=True,
        check=False,
    )
    if result.returncode != 0 or not result.stdout:
        print(f"设备截图失败：{device}")
        return None
    return cv2.imdecode(np.frombuffer(result.stdout, dtype=np.uint8), cv2.IMREAD_COLOR)


def find_latest_screenshot(directory):
    candidates = sorted(
        p for p in directory.glob("*.png") if re.fullmatch(r"\d{8}_\d{6}", p.stem)
    )
    return candidates[-1] if candidates else None


def main():
    parser = argparse.ArgumentParser(
        description="截取左下角御主装备按钮，裁剪礼装图标存入 礼装池/"
    )
    parser.add_argument(
        "name",
        nargs="?",
        help="礼装名（与 data/mystics 档案的 名称/模板 一致）；省略则按时间戳存文件，事后重命名",
    )
    parser.add_argument(
        "image",
        nargs="?",
        help="1280x720 截图路径；省略则通过 ADB 现场截图",
    )
    parser.add_argument(
        "port",
        nargs="?",
        type=parse_port,
        help="模拟器的 ADB TCP 端口，例如 5555",
    )
    parser.add_argument("--out", help="输出目录，默认 assets/template/礼装池")
    args = parser.parse_args()

    # 位置参数存在歧义（名字/截图/端口可省略）：纯数字 = 端口，
    # 含路径分隔符或图片后缀 = 截图路径，其余 = 礼装名
    port = args.port
    name = None
    image_path = None
    for value in (args.name, args.image):
        if value is None:
            continue
        if value.isdigit():
            if port is not None:
                parser.error("端口号只需提供一次")
            port = parse_port(value)
        elif (
            "/" in value
            or "\\" in value
            or value.lower().endswith((".png", ".jpg", ".jpeg", ".bmp"))
        ):
            if image_path is not None:
                parser.error("截图路径只需提供一次")
            image_path = value
        else:
            if name is not None:
                parser.error("礼装名只需提供一次")
            name = value

    template_dir = Path(__file__).resolve().parents[2] / "assets" / "template"

    if image_path:
        src = Path(image_path)
        if not src.is_file():
            print(f"未找到截图：{src}")
            return 1
        image = imread_unicode(src)
    else:
        adb = template_dir.parents[1] / "assets" / "platform-tools" / "adb.exe"
        device = connect_device(adb, port)
        if device is None:
            return 1
        image = capture_screenshot(adb, device)

    if image is None:
        print("截图读取失败。")
        return 1

    height, width = image.shape[:2]
    if (width, height) != SCREEN_SIZE:
        print(
            f"截图尺寸应为 {SCREEN_SIZE[0]}x{SCREEN_SIZE[1]}，实际为 {width}x{height}"
        )
        return 1

    out_dir = Path(args.out) if args.out else template_dir / "礼装池"
    out_dir.mkdir(parents=True, exist_ok=True)

    box_w, box_h = BOX_SIZE
    x, y = BOX
    crop = image[y : y + box_h, x : x + box_w]
    # 省略名字时按时间戳存（与 scap.py 命名一致），事后重命名为礼装名
    filename = name or datetime.now().strftime("%Y%m%d_%H%M%S")
    output = out_dir / f"{filename}.png"
    if not imwrite_unicode(output, crop):
        print(f"保存失败：{output}")
        return 1
    print(f"已保存：{output}")
    if name is None:
        print("提示：确认画面上是哪个礼装后，将文件重命名为礼装名（与档案 模板 一致）")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
