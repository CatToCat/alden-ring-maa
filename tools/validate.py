#!/usr/bin/env python3
"""校验 alden-ring-maa 的 PI V2 配置与 Pipeline 引用。"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def main() -> int:
    pi = load_json(ROOT / "interface.json")
    assert pi["interface_version"] == 2
    ctrl = pi["controller"][0]
    assert ctrl["type"] == "Win32"
    win32 = ctrl["win32"]
    assert "ELDEN RING" in win32["window_regex"]
    assert win32["screencap"] == "PrintWindow"
    assert win32["keyboard"] == "Seize"
    assert win32["mouse"] == "Seize"

    nodes: dict[str, dict] = {}
    for path in sorted((ROOT / "resource" / "pipeline").glob("*.json")):
        for name, node in load_json(path).items():
            assert name not in nodes, f"duplicate node: {name}"
            nodes[name] = node

    entries = {task["entry"] for task in pi["task"]}
    assert entries <= nodes.keys(), f"missing entries: {entries - nodes.keys()}"
    for name, node in nodes.items():
        for nxt in node.get("next", []):
            assert nxt in nodes, f"{name} -> missing {nxt}"
        if node.get("action") == "KeyDown":
            assert node.get("auto_up") is True, f"{name} must set auto_up"
        if node.get("action") == "TouchDown":
            assert node.get("auto_up") is True, f"{name} must set auto_up"

    for option in pi.get("option", {}).values():
        for case in option.get("cases", []):
            for node_name in case.get("pipeline_override", {}):
                assert node_name in nodes, f"option override missing node: {node_name}"

    print(f"OK: {len(nodes)} nodes, {len(pi['task'])} tasks, Win32 ELDEN RING window binding")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
