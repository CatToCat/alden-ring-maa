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
import threading
import time
from ctypes import wintypes as W
from pathlib import Path

u = C.WinDLL("user32", use_last_error=True)
k = C.WinDLL("kernel32", use_last_error=True)
winmm = C.WinDLL("winmm", use_last_error=True)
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
u.GetForegroundWindow.argtypes = []
u.GetForegroundWindow.restype = W.HWND
u.GetWindowTextW.argtypes = [W.HWND, W.LPWSTR, C.c_int]
u.GetWindowTextW.restype = C.c_int
u.GetClassNameW.argtypes = [W.HWND, W.LPWSTR, C.c_int]
u.GetClassNameW.restype = C.c_int
u.EnumWindows.argtypes = [C.WINFUNCTYPE(W.BOOL, W.HWND, W.LPARAM), W.LPARAM]
u.EnumWindows.restype = W.BOOL
u.IsWindowVisible.argtypes = [W.HWND]
u.IsWindowVisible.restype = W.BOOL
u.IsIconic.argtypes = [W.HWND]
u.IsIconic.restype = W.BOOL
u.ShowWindow.argtypes = [W.HWND, C.c_int]
u.ShowWindow.restype = W.BOOL
u.SetWindowPos.argtypes = [W.HWND, W.HWND, C.c_int, C.c_int, C.c_int, C.c_int, W.UINT]
u.SetWindowPos.restype = W.BOOL
u.SetForegroundWindow.argtypes = [W.HWND]
u.SetForegroundWindow.restype = W.BOOL
u.keybd_event.argtypes = [W.BYTE, W.BYTE, W.DWORD, C.c_size_t]
u.keybd_event.restype = None
k.GetCurrentProcess.restype = W.HANDLE
k.SetPriorityClass.argtypes = [W.HANDLE, W.DWORD]
k.SetPriorityClass.restype = W.BOOL
winmm.timeBeginPeriod.argtypes = [W.UINT]
winmm.timeBeginPeriod.restype = W.UINT
winmm.timeEndPeriod.argtypes = [W.UINT]
winmm.timeEndPeriod.restype = W.UINT
k.SetThreadExecutionState.argtypes = [W.DWORD]
k.SetThreadExecutionState.restype = W.DWORD

INPUT_MOUSE, INPUT_KEYBOARD = 0, 1
KEYEVENTF_EXTENDEDKEY, KEYEVENTF_KEYUP, KEYEVENTF_SCANCODE = 0x0001, 0x0002, 0x0008
MOUSEEVENTF_MOVE = 0x0001
BUTTONS = {"left": (0x0002, 0x0004), "right": (0x0008, 0x0010), "middle": (0x0020, 0x0040)}
REFOCUS_DELAY = 10.0  # 失焦后等待多少秒再尝试找回游戏窗口
KEY_RELEASE_GRACE = 0.020  # 已按住的键超过计划松开时间最多 20ms，由看门狗强制松开
HIGH_PRIORITY_CLASS, NORMAL_PRIORITY_CLASS = 0x80, 0x20
ES_CONTINUOUS, ES_SYSTEM_REQUIRED, ES_DISPLAY_REQUIRED = 0x80000000, 0x00000001, 0x00000002


def keep_awake() -> None:
    # 播放期间阻止系统息屏/睡眠；重放结束或异常退出时恢复系统默认策略
    try:
        k.SetThreadExecutionState(ES_CONTINUOUS | ES_SYSTEM_REQUIRED | ES_DISPLAY_REQUIRED)
    except OSError:
        pass


def allow_sleep() -> None:
    try:
        k.SetThreadExecutionState(ES_CONTINUOUS)
    except OSError:
        pass


def begin_timing() -> None:
    # 1ms 计时器 + 较高进程优先级，避免睡眠跨过按键松开时刻
    try:
        winmm.timeBeginPeriod(1)
        k.SetPriorityClass(k.GetCurrentProcess(), HIGH_PRIORITY_CLASS)
    except OSError:
        pass


def end_timing() -> None:
    try:
        k.SetPriorityClass(k.GetCurrentProcess(), NORMAL_PRIORITY_CLASS)
        winmm.timeEndPeriod(1)
    except OSError:
        pass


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


def game_foreground() -> bool:
    text = C.create_unicode_buffer(512)
    u.GetWindowTextW(u.GetForegroundWindow(), text, len(text))
    return "ELDEN RING" in text.value


def find_game_window() -> int | None:
    found: list[int] = []

    @C.WINFUNCTYPE(W.BOOL, W.HWND, W.LPARAM)
    def cb(hwnd, _):
        if not u.IsWindowVisible(hwnd):
            return True
        title = C.create_unicode_buffer(512)
        cls = C.create_unicode_buffer(256)
        u.GetWindowTextW(hwnd, title, len(title))
        u.GetClassNameW(hwnd, cls, len(cls))
        if "ELDEN RING" in title.value or "ELDEN RING" in cls.value:
            found.append(hwnd)
        return True

    u.EnumWindows(cb, 0)
    return found[0] if found else None


def refocus_game() -> bool:
    hwnd = find_game_window()
    if not hwnd:
        return False
    if u.IsIconic(hwnd):
        u.ShowWindow(hwnd, 9)  # SW_RESTORE
    u.SetWindowPos(hwnd, None, 0, 0, 0, 0, 0x0001 | 0x0002 | 0x0040)  # TOP|NOMOVE|NOSIZE|SHOWWINDOW
    u.SetForegroundWindow(hwnd)
    time.sleep(0.05)
    if not game_foreground():
        # 模拟一次 Alt 按键，解除系统的前台锁定，再尝试置前
        u.keybd_event(0x12, 0, 0, 0)
        u.keybd_event(0x12, 0, 2, 0)
        u.SetForegroundWindow(hwnd)
        time.sleep(0.05)
    if not game_foreground():
        u.SetWindowPos(hwnd, W.HWND(-1), 0, 0, 0, 0, 0x0001 | 0x0002 | 0x0003)  # TOPMOST
        u.SetWindowPos(hwnd, W.HWND(-2), 0, 0, 0, 0, 0x0001 | 0x0002 | 0x0003)  # NOTOPMOST
        time.sleep(0.05)
    return game_foreground()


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


def key_release_times(events: list[dict]) -> dict[int, float]:
    """每个“真正开始按住”的 key-down 事件下标 -> 对应 key-up 的时间戳。"""
    pending: dict[tuple[int, bool], int] = {}
    result: dict[int, float] = {}
    for i, e in enumerate(events):
        if e.get("type") != "key":
            continue
        ident = (e["scan"], e["extended"])
        if e["down"]:
            if ident not in pending:
                pending[ident] = i
        elif ident in pending:
            result[pending.pop(ident)] = e["t"]
    return result


def run(events: list[dict]) -> None:
    release_times = key_release_times(events)
    logical_keys: set[tuple[int, bool]] = set()
    logical_buttons: set[str] = set()
    logical_release_t: dict[tuple[int, bool], float] = {}
    pressed_keys: set[tuple[int, bool]] = set()
    pressed_buttons: set[str] = set()
    active_deadlines: dict[tuple[int, bool], float] = {}
    state_lock = threading.Lock()
    stop_watchdog = threading.Event()
    start = time.perf_counter()
    index = 0
    paused = 0.0
    last_check = 0.0

    def release_physical() -> None:
        with state_lock:
            keys = list(pressed_keys)
            buttons = list(pressed_buttons)
            pressed_keys.clear()
            pressed_buttons.clear()
            active_deadlines.clear()
        for scan, extended in keys:
            try:
                key(scan, extended, False)
            except OSError:
                pass
        for button in buttons:
            try:
                mouse(flags=BUTTONS[button][1])
            except OSError:
                pass

    def restore_logical_keys() -> None:
        for ident in list(logical_keys):
            with state_lock:
                if ident in pressed_keys:
                    continue
                pressed_keys.add(ident)
                rel = logical_release_t.get(ident)
                if rel is not None:
                    active_deadlines[ident] = start + paused + rel
            try:
                key(ident[0], ident[1], True)
            except OSError:
                pass

    def watchdog() -> None:
        # 主循环如果因系统卡顿/调度延迟没来得及松开按键，这里到点兜底松开
        while not stop_watchdog.wait(0.001):
            now = time.perf_counter()
            due: list[tuple[int, bool]] = []
            with state_lock:
                for ident in list(active_deadlines):
                    if now >= active_deadlines[ident] + KEY_RELEASE_GRACE:
                        active_deadlines.pop(ident, None)
                        if ident in pressed_keys:
                            pressed_keys.discard(ident)
                            due.append(ident)
            for ident in due:
                try:
                    key(ident[0], ident[1], False)
                except OSError:
                    pass

    def recover_focus() -> None:
        nonlocal paused
        # 先松开已经按下的键，避免失焦期间游戏继续前进/转向
        release_physical()
        logical_buttons.clear()  # 点击被失焦打断，不补按
        t0 = time.perf_counter()
        # 给游戏 10 秒时间自行恢复焦点；超时后主动把游戏窗口拉回前台
        while time.perf_counter() - t0 < REFOCUS_DELAY:
            if game_foreground():
                break
            time.sleep(0.02)
        if not game_foreground():
            while not game_foreground():
                if refocus_game():
                    break
                time.sleep(0.5)
        paused += time.perf_counter() - t0
        restore_logical_keys()  # 恢复时间轴仍处于按住状态的键（如 W），保持位移一致

    begin_timing()
    keep_awake()
    wd = threading.Thread(target=watchdog, name="key-watchdog", daemon=True)
    wd.start()
    try:
        while index < len(events):
            now = time.perf_counter()
            if now - last_check >= 0.004:
                last_check = now
                if not game_foreground():
                    recover_focus()
                    last_check = time.perf_counter()
                    continue
            e = events[index]
            rem = (start + paused + e["t"]) - now
            if rem > 0:
                if rem > 0.002:
                    time.sleep(min(rem - 0.001, 0.004))
                continue
            if e["type"] in ("key", "button"):
                if not game_foreground():
                    recover_focus()
                    last_check = time.perf_counter()
                    continue  # 失焦恢复后重新按原时间轴发送这个事件
                last_check = time.perf_counter()
            idx = index
            index += 1
            kind = e["type"]
            if kind == "key":
                ident = (e["scan"], e["extended"])
                if e["down"]:
                    if ident not in logical_keys:
                        logical_keys.add(ident)
                        if idx in release_times:
                            logical_release_t[ident] = release_times[idx]
                        with state_lock:
                            if ident not in pressed_keys:
                                pressed_keys.add(ident)
                                rel = logical_release_t.get(ident)
                                if rel is not None:
                                    active_deadlines[ident] = start + paused + rel
                        key(ident[0], ident[1], True)
                elif ident in logical_keys:
                    logical_keys.discard(ident)
                    logical_release_t.pop(ident, None)
                    with state_lock:
                        was_pressed = ident in pressed_keys
                        pressed_keys.discard(ident)
                        active_deadlines.pop(ident, None)
                    if was_pressed:
                        key(ident[0], ident[1], False)
            elif kind == "button":
                button = e["button"]
                if e["down"]:
                    if button not in logical_buttons:
                        logical_buttons.add(button)
                        pressed_buttons.add(button)
                        mouse(flags=BUTTONS[button][0])
                elif button in logical_buttons:
                    logical_buttons.discard(button)
                    if button in pressed_buttons:
                        pressed_buttons.discard(button)
                        mouse(flags=BUTTONS[button][1])
            else:
                mouse(e["dx"], e["dy"])
    finally:
        stop_watchdog.set()
        wd.join(timeout=1.0)
        release_physical()
        allow_sleep()
        end_timing()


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
