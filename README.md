# ELDEN RING - MAA

单机游戏《ELDEN RING》的 MaaFramework Win32 自动刷卢恩脚本（MAA 界面工程）。

## 目标

在 MAA 界面里绑定已启动的 `ELDEN RING™` 窗口，选择“崖边法术刷卢恩（循环）”任务并开始。脚本按**固定脚本**执行：

- 启动先传送复位一次：`M` 打开地图 → `F` 打开赐福一览 → `Enter` 传送 → `Enter` 确认 → 等加载回出生画面；
- 每轮执行一遍校准过的键鼠操作时间轴（录制文件 → `resource/data/round.json`，见下），然后再次传送复位；
- 循环指定轮数，结束后停在出生画面。

不读游戏内存、不修改游戏文件、不在运行时识别罗盘/提示/血量；模板匹配只用于地图、赐福一览、传送确认、回到游戏画面这几个界面确认。

## 运行前条件

- 游戏已启动并加载存档，处于主画面（HUD 可见、没有打开任何菜单）。
- 游戏窗口在前台；脚本运行期间不要操作鼠标键盘。
- 启动脚本的进程需要有权限向前台窗口发送输入（建议用管理员或游戏同权限运行 MAA 界面）。

## 组件版本

- MaaFramework 原生运行库：**6.0.0**（由 MFAAvalonia 2.17.0-beta.1 随包提供）
- MFAAvalonia：**2.17.0-beta.1**
- 项目协议：ProjectInterface V2 / Pipeline v1

## 目录

```text
alden-ring-maa/
├── interface.json                     # 控制器、资源、任务、选项与预设
├── start-maa.bat                      # 启动 MAA 界面
├── resource/
│   ├── default_pipeline.json
│   ├── data/round.json                # 单轮键鼠时间轴（录制校准后固定写入）
│   ├── image/                         # 界面确认模板
│   │   ├── map_title.png              # 地图界面左上角
│   │   ├── grace_list.png             # 赐福一览
│   │   ├── teleport_confirm.png       # 传送确认框
│   │   └── hud_bars.png               # 游戏画面左上角血条（不含卢恩数字）
│   ├── pipeline/farm_loop.json        # 复位链 + 循环门 + 单轮重放
│   └── tools/replay_macro.py          # 按 round.json 重放一轮（pyw + SendInput）
├── tools/
│   ├── validate.py                    # 结构校验
│   ├── probe_window.py                # 只读窗口探测与 PrintWindow 截图
│   ├── run_task.py                    # 通过 MaaFramework Python 绑定直接跑任务
│   ├── release/link-ui.bat            # 把项目链接进 UI 目录
│   └── launch/launch.bat              # 以管理员身份启动 UI
└── .local/                            # 已 gitignore：独立 UI 与下载包
```

## 启动 MAA 界面

双击根目录的 **`start-maa.bat`**（以管理员身份启动 MAA UI；等价于 `tools\launch\launch.bat`）。
也可以直接运行 `.local\MFAAvalonia-v2.17.0-beta.1-win-x64\MFAAvalonia.exe`。

首次使用，或修改过 `interface.json` / `resource/` 后，先以管理员身份运行 `tools\release\link-ui.bat` 链接资源，再启动界面。

## 使用

1. 启动《ELDEN RING》，关闭游戏内菜单，进入主画面。
2. 以管理员身份运行 `tools\release\link-ui.bat`，把 `interface.json` 与 `resource/` 链接进 `.local\MFAAvalonia-v2.17.0-beta.1-win-x64\`。
3. 双击 `start-maa.bat` 启动 MAA UI。
4. 在 UI 中选择：
   - 控制器：`ELDEN RING PC 端`
   - 资源：`默认 PC 资源`
   - 预设：`默认（重复 1 轮）`
   - 任务：`崖边法术刷卢恩（循环）`
   - 选项“重复次数”：正整数（默认 1）
5. 点击“开始任务”。总传送次数 = 重复次数 + 1（启动复位 1 次）。

## 单轮时间轴（`resource/data/round.json`）

由手工录制并经实机校准的 `macro.json` 截取“单轮”部分生成：去掉前面的启动复位，保留从第一次鼠标移动开始到单轮结束为止的全部事件，时间戳归零。`events` 里每条记录：

- `type: "move"`：鼠标相对位移 `dx` / `dy`；
- `type: "key"`：`scan`（扫描码）、`extended`（是否扩展键）、`down`（按下/抬起）；W=17、S=31、D=32、V=47；
- `type: "button"`：`button: "left"`、`down`；
- `t`：相对单轮开始的秒数（保留微秒）。

`resource/tools/replay_macro.py` 用 Win32 `SendInput` 按时间戳重放，结束时（含异常）自动抬起仍处于按下状态的键和鼠标按键。重放使用 1ms 计时器、较高进程优先级和混合休眠/自旋来保持按键松开时刻准确，另有看门狗线程在按住超过计划松开时间 20ms 后强制松开按键，避免系统卡顿导致 W 多走一段。重放期间通过 `SetThreadExecutionState` 阻止系统自动息屏/休眠，结束或异常退出时恢复系统默认息屏策略。重放期间如果游戏窗口意外失焦：立即松开已按下的键/鼠标键并暂停时间轴，等待 **10 秒**让游戏自行恢复；10 秒后仍未恢复则自动把 ELDEN RING 窗口拉回前台，找回焦点后恢复时间轴上仍处于按住状态的键并继续剩余时间轴（暂停时间不计入后续节奏）。时间轴里的鼠标移动是**相对位移**，要与录制时的镜头/位置状态一致才能复现；因此每轮开始前都要通过传送复位回到同一个出生状态。

修改手感或校准后，用同一工作区的操作录制工具重新录制 `macro.json`，再按同样方式截取单轮更新 `round.json`（录制脚本不在本仓库中）。

## 验证情况

- 窗口探测：`ELDEN RING™`，类名同为 `ELDEN RING™`，客户端客户区 `1706x960`。
- 截图：`PrintWindow` 使用 `PW_RENDERFULLCONTENT`（flag=2）可获得真实游戏画面。
- 输入方式：项目使用 `Seize`（前台 SendInput）；游戏失焦时不会生效。
- 模板打分（所有历史截图交叉对比）：`map_title` / `grace_list` / `teleport_confirm` 在各界面约 0.92~1.0、其他界面 <0.4；`hud_bars` 在游戏画面约 0.93~1.0、其他界面 <0.33。
- `replay_macro.py` 单测：短时间轴时序误差 <0.01s；模拟 `SendInput` 失败时会释放已按下的键。

## 安全边界

- 仅匹配标题/类名包含 `ELDEN RING` 的窗口，不设 `.*` 通配。
- 模板匹配只用于复位流程的界面确认，失败时任务会按超时停止，不会盲目继续发送按键。
- 重放脚本不读写游戏内存、不修改游戏文件/存档，只发送键盘扫描码、鼠标相对位移和鼠标按键。
- 目前只实现标准 `replay_macro.py` 的单轮重放；无限循环由界面“重复次数”控制总轮数。
