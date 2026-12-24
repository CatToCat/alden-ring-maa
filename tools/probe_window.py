#!/usr/bin/env python3
"""只读探测：查找 ELDEN RING 窗口并用 PrintWindow(PW_RENDERFULLCONTENT) 截图。

不发送任何游戏输入。用法：
    py tools/probe_window.py [-o shot.jpg]
"""
from __future__ import annotations

import argparse
import ctypes
from ctypes import wintypes
from pathlib import Path

import numpy as np
from PIL import Image

u = ctypes.windll.user32
g = ctypes.windll.gdi32
CB = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)


class BITMAPINFOHEADER(ctypes.Structure):
    _fields_ = [
        ("biSize", wintypes.DWORD),
        ("biWidth", wintypes.LONG),
        ("biHeight", wintypes.LONG),
        ("biPlanes", wintypes.WORD),
        ("biBitCount", wintypes.WORD),
        ("biCompression", wintypes.DWORD),
        ("biSizeImage", wintypes.DWORD),
        ("biXPelsPerMeter", wintypes.LONG),
        ("biYPelsPerMeter", wintypes.LONG),
        ("biClrUsed", wintypes.DWORD),
        ("biClrImportant", wintypes.DWORD),
    ]


def find_window() -> tuple[int, str, str, int]:
    found = []

    def cb(hwnd, _):
        if not u.IsWindowVisible(hwnd):
            return True
        title = ctypes.create_unicode_buffer(512)
        cls = ctypes.create_unicode_buffer(256)
        u.GetWindowTextW(hwnd, title, 512)
        u.GetClassNameW(hwnd, cls, 256)
        if "ELDEN RING" in title.value or "ELDEN RING" in cls.value:
            pid = wintypes.DWORD()
            u.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
            rect = wintypes.RECT()
            u.GetClientRect(hwnd, ctypes.byref(rect))
            if rect.right > 100 and rect.bottom > 100:
                found.append((hwnd, title.value, cls.value, pid.value))
        return True

    u.EnumWindows(CB(cb), 0)
    if not found:
        raise SystemExit("没有找到 ELDEN RING 窗口")
    return found[0]


def capture(hwnd: int, path: Path) -> tuple[int, int, float]:
    rect = wintypes.RECT()
    u.GetClientRect(hwnd, ctypes.byref(rect))
    w, h = rect.right, rect.bottom
    dc = u.GetWindowDC(hwnd)
    mem = g.CreateCompatibleDC(dc)
    bmp = g.CreateCompatibleBitmap(dc, w, h)
    g.SelectObject(mem, bmp)
    ok = u.PrintWindow(hwnd, mem, 2)  # PW_RENDERFULLCONTENT
    bi = BITMAPINFOHEADER()
    bi.biSize = ctypes.sizeof(BITMAPINFOHEADER)
    bi.biWidth = w
    bi.biHeight = -h
    bi.biPlanes = 1
    bi.biBitCount = 32
    buf = ctypes.create_string_buffer(w * h * 4)
    g.GetDIBits(mem, bmp, 0, h, buf, ctypes.byref(bi), 0)
    img = Image.frombuffer("RGBA", (w, h), buf, "raw", "BGRA", 0, 1).convert("RGB")
    g.DeleteObject(bmp)
    g.DeleteDC(mem)
    u.ReleaseDC(hwnd, dc)
    if not ok:
        raise SystemExit("PrintWindow 失败")
    path.parent.mkdir(parents=True, exist_ok=True)
    img.save(path)
    arr = np.asarray(img, dtype=np.float32)
    return w, h, float(arr.std())


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("-o", "--output", type=Path, default=Path(".local/probe-shot.jpg"))
    args = p.parse_args()
    hwnd, title, cls, pid = find_window()
    w, h, std = capture(hwnd, args.output)
    print(
        f"hwnd={hwnd} title={title.encode('ascii', 'replace').decode()} "
        f"class={cls.encode('ascii', 'replace').decode()} pid={pid} "
        f"size={w}x{h} std={std:.2f} shot={args.output}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
