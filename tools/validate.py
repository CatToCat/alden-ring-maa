#!/usr/bin/env python3
"""校验 alden-ring-maa 的 PI V2 配置与 Pipeline 引用。"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

PIPELINE_NAMES = {
    "DirectHit",
    "TemplateMatch",
    "FeatureMatch",
    "ColorMatch",
    "OCR",
    "NeuralNetworkClassify",
    "NeuralNetworkDetect",
    "And",
    "Or",
    "Custom",
}
ACTION_NAMES = {
    "DoNothing",
    "Click",
    "LongPress",
    "Swipe",
    "MultiSwipe",
    "TouchDown",
    "TouchMove",
    "TouchUp",
    "ClickKey",
    "LongPressKey",
    "KeyDown",
    "KeyUp",
    "InputText",
    "BindTarget",
    "StartApp",
    "StopApp",
    "StopTask",
    "Scroll",
    "Command",
    "Shell",
    "Screencap",
    "Custom",
}


def load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def main() -> int:
    pi = load_json(ROOT / "interface.json")
    assert pi["interface_version"] == 2
    assert not (ROOT / "resource" / "pipeline" / "probe.json").exists(), "old probe pipeline still exists"

    ctrl = pi["controller"][0]
    assert ctrl["type"] == "Win32"
    win32 = ctrl["win32"]
    assert "ELDEN RING" in win32["window_regex"]
    assert win32["screencap"] == "PrintWindow"
    assert win32["keyboard"] == "Seize"
    assert win32["mouse"] == "Seize"

    assert len(pi["task"]) == 1, "only the farm loop task should remain"
    task = pi["task"][0]
    assert task["entry"] == "FarmLoopStart"
    assert task["option"] == ["Repeat Count"]

    option = pi["option"]["Repeat Count"]
    assert option["type"] == "input"
    assert len(option["inputs"]) == 1
    field = option["inputs"][0]
    assert field["pipeline_type"] == "int"
    assert field["verify"] == "^[1-9][0-9]*$"
    assert option["pipeline_override"] == {"LoopGate": {"max_hit": "{count}"}}

    nodes: dict[str, dict] = {}
    for path in sorted((ROOT / "resource" / "pipeline").glob("*.json")):
        for name, node in load_json(path).items():
            assert name not in nodes, f"duplicate node: {name}"
            nodes[name] = node

    entries = {t["entry"] for t in pi["task"]}
    assert entries <= nodes.keys(), f"missing entries: {entries - nodes.keys()}"

    image_dir = ROOT / "resource" / "image"
    referenced_images: set[str] = set()
    for name, node in nodes.items():
        rec = node.get("recognition", "DirectHit")
        act = node.get("action", "DoNothing")
        assert rec in PIPELINE_NAMES, f"{name}: bad recognition {rec}"
        assert act in ACTION_NAMES, f"{name}: bad action {act}"
        for nxt in node.get("next", []):
            assert nxt in nodes, f"{name} -> missing {nxt}"
        if node.get("action") == "KeyDown":
            assert node.get("auto_up") is True, f"{name} must set auto_up"
        if node.get("action") == "TouchDown":
            assert node.get("auto_up") is True, f"{name} must set auto_up"
        if rec == "TemplateMatch":
            templates = node.get("template", [])
            assert templates, f"{name}: TemplateMatch needs template"
            for tpl in templates:
                assert (image_dir / tpl).is_file(), f"{name}: missing template {tpl}"
                referenced_images.add(tpl)
        if act == "Command":
            args = node.get("args", [])
            for arg in args:
                if arg.startswith("{RESOURCE_DIR}/"):
                    rel = arg[len("{RESOURCE_DIR}/"):]
                    assert (ROOT / "resource" / rel).is_file(), f"{name}: missing resource file {rel}"
        if act == "Command":
            assert node.get("exec") in ("py", "pyw", "python", "pythonw"), f"{name}: unexpected exec"

    for option_name, opt in pi.get("option", {}).items():
        for case in opt.get("cases", []):
            for node_name in case.get("pipeline_override", {}):
                assert node_name in nodes, f"{option_name}: override missing node {node_name}"
        for node_name in opt.get("pipeline_override", {}):
            assert node_name in nodes, f"{option_name}: override missing node {node_name}"

    assert "LoopGate" in nodes and "Finish" in nodes
    assert nodes["LoopGate"]["next"] == ["RoundPlay"]
    assert nodes["WaitInitial"]["next"] == ["LoopGate", "Finish"]
    assert nodes["RoundPlay"]["action"] == "Command"
    assert nodes["RoundPlay"]["next"] == ["ResetOpenMap"]
    assert "RotateLeft" not in nodes and "WalkToEdge" not in nodes and "PressV" not in nodes
    round_data = ROOT / "resource" / "data" / "round.json"
    assert round_data.is_file(), "missing round.json"
    events = load_json(round_data)["events"]
    assert events and events[0]["t"] == 0 and events[-1]["t"] > 0

    # Repo docs/config must not carry local absolute paths.
    for path in [ROOT / "interface.json", ROOT / "README.md", *sorted((ROOT / "resource").rglob("*.json"))]:
        text = path.read_text(encoding="utf-8")
        for bad in ("F:\\", "C:\\", "nikke-maafw"):
            assert bad not in text, f"{path}: forbidden text {bad}"

    print(
        f"OK: {len(nodes)} nodes, 1 task, {len(referenced_images)} templates, Win32 ELDEN RING window binding"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
