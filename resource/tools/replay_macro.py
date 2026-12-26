#!/usr/bin/env python3
"""按录制时间轴重放一轮固定操作（纯标准库，Win32 SendInput）。

由 MAA pipeline 的 Command 动作调用：
    pyw replay_macro.py {RESOURCE_DIR}/data/round.json

输入数据来自手工录制并校准过的 macro.json（单轮部分），只发送键盘扫描码、
鼠标相对位移和鼠标按键，不读游戏内存、不修改游戏文件。无论正常结束或异常，
都会抬起本次按下且仍处于按下状态的键和鼠标键。
"""
from __future__ import annotations

import ctypes as C
import json
import sys
import time
from ctypes import wintypes as W
from pathlib import Path

u = C.WinDLL("user32", use_last_error=True)
PTR = C.c_size_t


class MOUSE(C.Structure):
    _fields_ = [
        ("dx", W.LONG), ("dy", W.LONG), ("data", W.DWORD),
        ("flags", W.DWORD), ("time", W.DWORD), ("extra", PTR),
    ]


class KEY(C.Structure):
    _fields_ = [
        ("vk", W.WORD), ("scan", W.WORD), ("flags", W.DWORD),
        ("time", W.DWORD), ("extra", PTR),
    ]


class HARDWARE(C.Structure):
    _fields_ = [("msg", W.DWORD), ("lo", W.WORD), ("hi", W.WORD)]


class UNION(C.Union):
    _fields_ = [("mouse", MOUSE), ("key", KEY), ("hardware", HARDWARE)]


class INPUT(C.Structure):
    _fields_ = [("type", W.DWORD), ("data", UNION)]


u.SendInput.argtypes = [W.UINT, C.POINTER(INPUT), C.c_int]
u.SendInput.restype = W.UINT

INPUT_MOUSE, INPUT_KEYBOARD = 0, 1
KEYEVENTF_EXTENDEDKEY, KEYEVENTF_KEYUP, KEYEVENTF_SCANCODE = 0x0001, 0x0002, 0x0008
MOUSEEVENTF_MOVE = 0x0001
BUTTONS = {"left": (0x0002, 0x0004), "right": (0x0008, 0x0010), "middle": (0x0020, 0x0040)}


def send(inp: INPUT) -> None:
    if u.SendInput(1, C.byref(inp), C.sizeof(INPUT)) != 1:
        raise OSError(C.get_last_error(), "SendInput 失败，请手动释放按键")


def key(scan: int, extended: bool, down: bool) -> None:
    inp = INPUT()
    inp.type = INPUT_KEYBOARD
    flags = KEYEVENTF_SCANCODE | (KEYEVENTF_EXTENDEDKEY if extended else 0) | (0 if down else KEYEVENTF_KEYUP)
    inp.data.key = KEY(0, scan, flags, 0, 0)
    send(inp)


def mouse(dx: int = 0, dy: int = 0, flags: int = MOUSEEVENTF_MOVE) -> None:
    inp = INPUT()
    inp.type = INPUT_MOUSE
    inp.data.mouse = MOUSE(dx, dy, 0, flags, 0, 0)
    send(inp)


def load(path: Path) -> list[dict]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or data.get("version") != 1 or not isinstance(data.get("events"), list):
        raise ValueError("round.json 格式不正确")
    events = data["events"]
    previous = -1.0
    for e in events:
        t = e.get("t")
        typ = e.get("type")
        if isinstance(t, bool) or not isinstance(t, (int, float)) or not previous <= t <= 86400:
            raise ValueError("事件时间无效")
        previous = t
        if typ == "key":
            if type(e.get("scan")) is not int or not 1 <= e["scan"] <= 255:
                raise ValueError("键盘事件无效")
            if type(e.get("extended")) is not bool or type(e.get("down")) is not bool:
                raise ValueError("键盘事件无效")
        elif typ == "move":
            if any(type(e.get(n)) is not int or abs(e[n]) > 32767 for n in ("dx", "dy")):
                raise ValueError("鼠标移动无效")
        elif typ == "button":
            if e.get("button") not in BUTTONS or type(e.get("down")) is not bool:
                raise ValueError("鼠标按钮无效")
        else:
            raise ValueError("未知事件")
    return events


def run(events: list[dict]) -> None:
    held_keys: set[tuple[int, bool]] = set()
    held_buttons: set[str] = set()
    start = time.perf_counter()
    index = 0
    try:
        while index < len(events):
            delay = events[index]["t"] - (time.perf_counter() - start)
            if delay > 0:
                time.sleep(min(delay, 0.005))
                continue
            e = events[index]
            index += 1
            kind = e["type"]
            if kind == "key":
                ident = (e["scan"], e["extended"])
                if e["down"]:
                    if ident not in held_keys:
                        held_keys.add(ident)
                        key(ident[0], ident[1], True)
                elif ident in held_keys:
                    key(ident[0], ident[1], False)
                    held_keys.remove(ident)
            elif kind == "button":
                button = e["button"]
                if e["down"]:
                    if button not in held_buttons:
                        held_buttons.add(button)
                        mouse(flags=BUTTONS[button][0])
                elif button in held_buttons:
                    mouse(flags=BUTTONS[button][1])
                    held_buttons.remove(button)
            else:
                mouse(e["dx"], e["dy"])
    finally:
        for scan, extended in list(held_keys):
            try:
                key(scan, extended, False)
            except OSError:
                pass
        for button in list(held_buttons):
            try:
                mouse(flags=BUTTONS[button][1])
            except OSError:
                pass


def main() -> int:
    default = Path(__file__).resolve().parents[1] / "data" / "round.json"
    path = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else default
    events = load(path)
    if not events:
        raise ValueError("round.json 没有事件")
    run(events)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
