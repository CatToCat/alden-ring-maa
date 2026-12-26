#!/usr/bin/env python3
"""用 MaaFramework 6.0.0 Python 绑定直接跑崖边刷卢恩循环（调试/验收用）。

不读游戏内存、不修改游戏文件。需要游戏窗口已打开且处于主画面。
用法（工作区根目录）：
    PYTHONPATH=.local/pylibs py tools/run_task.py --count 1
    PYTHONPATH=.local/pylibs py tools/run_task.py --count 2
"""
from __future__ import annotations

import argparse
import ctypes
import json
import sys
import time
from ctypes import wintypes
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / ".local" / "pylibs"))

from maa.controller import (  # noqa: E402
    MaaWin32InputMethodEnum as INPUT,
    MaaWin32ScreencapMethodEnum as SC,
    Win32Controller,
)
from maa.resource import Resource  # noqa: E402
from maa.tasker import Tasker  # noqa: E402

u = ctypes.windll.user32
CB = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)


def find_game() -> int:
    found = []

    def cb(hwnd, _):
        if not u.IsWindowVisible(hwnd):
            return True
        title = ctypes.create_unicode_buffer(512)
        cls = ctypes.create_unicode_buffer(256)
        u.GetWindowTextW(hwnd, title, 512)
        u.GetClassNameW(hwnd, cls, 256)
        if "ELDEN RING" in title.value and "ELDEN RING" in cls.value:
            found.append(hwnd)
        return True

    u.EnumWindows(CB(cb), 0)
    if not found:
        raise SystemExit("找不到 ELDEN RING 游戏窗口")
    return found[0]


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--count", type=int, default=1, help="重复次数（正值）")
    p.add_argument("--input", choices=("Seize", "PostMessage", "LegacyEvent"), default="Seize")
    p.add_argument("--override", default="{}", help="额外 pipeline_override JSON（调试用）")
    args = p.parse_args()
    if args.count < 0:
        raise SystemExit("--count 不能为负数（0 仅用于调试复位链）")

    hwnd = find_game()
    u.keybd_event(0x12, 0, 0, 0)
    u.keybd_event(0x12, 0, 2, 0)
    u.SetForegroundWindow(wintypes.HWND(hwnd))
    time.sleep(0.3)

    res = Resource()
    assert res.post_bundle(str(ROOT / "resource")).wait().succeeded
    method = getattr(INPUT, args.input)
    ctrl = Win32Controller(hwnd, SC.PrintWindow, method, method)
    assert ctrl.post_connection().wait().succeeded

    tasker = Tasker()
    assert tasker.bind(res, ctrl)
    override: dict = json.loads(args.override)
    override.setdefault("LoopGate", {})["max_hit"] = args.count
    job = tasker.post_task("FarmLoopStart", override)
    result = job.wait()
    detail = job.get()
    print(f"count={args.count} succeeded={result.succeeded}")
    print(f"entry={detail.entry} status={detail.status} nodes={len(detail.node_id_list)}")
    for nid in detail.node_id_list:
        nd = tasker.get_node_detail(nid)
        print(
            f"  {nd.name}: hit={nd.recognition.hit} action={nd.action.action} "
            f"success={nd.action.success} detail={nd.action.raw_detail}"
        )
    return 0 if result.succeeded else 1


if __name__ == "__main__":
    raise SystemExit(main())
