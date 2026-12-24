# ELDEN RING - MAA

单机游戏《ELDEN RING》的 MaaFramework Win32 输入可行性验证项目。

## 目标

在 MAA 界面里绑定已启动的 `ELDEN RING™` 窗口，点击“开始任务”后执行一次短距离移动与一次攻击，用于验证控制链路是否可用。不做自动刷卢恩循环，不读取或修改游戏内存。

## 组件版本

- MaaFramework 原生运行库：**6.0.0**（由 MFAAvalonia 2.17.0-beta.1 随包提供）
- MFAAvalonia：**2.17.0-beta.1**
- 项目协议：ProjectInterface V2 / Pipeline v1

## 目录

```text
alden-ring-maa/
├── interface.json                     # 控制器、资源、任务分组、选项与预设
├── start-maa.bat                      # 启动 MAA 界面
├── resource/
│   ├── default_pipeline.json
│   └── pipeline/probe.json            # 单次移动+攻击流程
├── tools/
│   ├── validate.py                    # 结构校验
│   ├── probe_window.py                # 只读窗口探测与 PrintWindow 截图
│   ├── run_probe.py                   # 通过 MaaFramework Python 绑定执行同一流程
│   ├── release/link-ui.bat            # 把项目链接进 UI 目录
│   └── launch/launch.bat              # 以管理员身份启动 UI
└── .local/                            # 已 gitignore：独立 UI 与下载包
```

## 启动 MAA 界面

双击根目录的 **`start-maa.bat`**（以管理员身份启动 MAA UI；等价于 `tools\launch\launch.bat`）。
也可以直接运行 `.local\MFAAvalonia-v2.17.0-beta.1-win-x64\MFAAvalonia.exe`。

首次使用，或修改过 `interface.json` / `resource/` 后，先以管理员身份运行 `tools\release\link-ui.bat` 链接资源，再启动界面。

## 使用

1. 启动《ELDEN RING》，关闭游戏内菜单，进入可移动状态。
2. 以管理员身份运行 `tools\release\link-ui.bat`，把 `interface.json` 与 `resource/` 链接进 `.local\MFAAvalonia-v2.17.0-beta.1-win-x64\`。
3. 双击 `start-maa.bat` 启动 MAA UI。
4. 在 UI 中选择：
   - 控制器：`ELDEN RING PC 端`
   - 资源：`默认 PC 资源`
   - 预设：`单次验证`
   - 任务：`0. 移动并攻击一次`
5. 点击“开始任务”。任务会置顶并聚焦游戏窗口，按所选方向移动一段距离，再按一次所选攻击键后结束。
6. 观察游戏内人物是否移动并攻击。可通过任务选项调整方向、时长和攻击鼠标键。

## 验证情况

- 窗口探测：`ELDEN RING™`，类名同为 `ELDEN RING™`，客户端客户区 `1706x960`。
- 截图：`PrintWindow` 使用 `PW_RENDERFULLCONTENT`（flag=2）可获得真实游戏画面；MaaFramework 的 `PrintWindowScreencap` 使用 `PW_CLIENTONLY | PW_RENDERFULLCONTENT`，同属该路径。
- 输入方式实测结论：`PostMessage` 虽然节点全部返回成功，但游戏画面变化低于静止基线，未驱动角色；`Seize`（前台 SendInput + 临时置顶）实测角色明显前进并挥剑。项目默认使用 `Seize`，需要游戏窗口可见且处于前台，运行期间不要操作键鼠。
- 本项目只匹配标题/类名包含 `ELDEN RING` 的窗口；`Seize` 会短暂置顶该窗口并接管输入，任务结束自动释放。

## 安全边界

- 仅匹配标题/类名包含 `ELDEN RING` 的窗口，不设 `.*` 通配。
- 任务执行一次即结束，没有循环；`KeyDown`/`TouchDown` 均设置 `auto_up: true`，异常停止时自动抬起。
- 不修改游戏文件、存档或进程内存。
