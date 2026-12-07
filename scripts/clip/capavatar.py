import argparse
import re
import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np

# scap 在 scripts/ 下，clip/ 里的脚本直接跑 import 不到，补上父目录
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scap import find_single_tcp_device, parse_port

# 编成/更替界面六个从者头像的固定裁剪框（左上角坐标），1280x720
BOXES = [
    ("1.png", 60, 311),
    ("2.png", 260, 311),
    ("3.png", 460, 311),
    ("4.png", 660, 311),
    ("5.png", 860, 311),
    ("6.png", 1060, 311),
]
BOX_SIZE = (155, 108)  # 宽 x 高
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
    parser = argparse.ArgumentParser(description="截取编成界面并裁剪出六个从者头像模板")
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
    parser.add_argument("--out", help="输出目录，默认 assets/template")
    args = parser.parse_args()

    # 两个可选位置参数存在歧义：纯数字按端口号处理
    port = args.port
    image_path = args.image
    if image_path is not None and image_path.isdigit():
        if port is not None:
            parser.error("端口号只需提供一次")
        image_path, port = None, parse_port(image_path)

    template_dir = Path(__file__).resolve().parents[1] / "assets" / "template"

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

    out_dir = Path(args.out) if args.out else template_dir
    out_dir.mkdir(parents=True, exist_ok=True)

    box_w, box_h = BOX_SIZE
    for name, x, y in BOXES:
        crop = image[y : y + box_h, x : x + box_w]
        output = out_dir / name
        if not imwrite_unicode(output, crop):
            print(f"保存失败：{output}")
            return 1
        print(f"已保存：{output}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
