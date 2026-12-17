# NFF Hotline

<div align="center">
  <img src="assets/logo/logo.png" width="300" alt="logo">

  [![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
  [![PySide6](https://img.shields.io/badge/PySide6-41CD52?logo=qt&logoColor=white)](https://doc.qt.io/qtforpython/)
  [![OpenCV](https://img.shields.io/badge/OpenCV-5C3EE8?logo=opencv&logoColor=white)](https://opencv.org/)
  [![ADB](https://img.shields.io/badge/ADB-3DDC84?logo=android&logoColor=white)](https://developer.android.com/tools/adb)
  [![uv](https://img.shields.io/badge/uv-DE5FE9?logo=uv&logoColor=white)](https://docs.astral.sh/uv/)
</div>

> **这里是 NFF 热线♡**
>
> 听闻御主的周回永远刷不完，NFF 特此派驻精明能干的女秘书一名，前来赴任。
>
> 日常、活动、Free 本，呼叫中心全部接单。您只管躺着休息，剩下的将移交 NFF ♡
>
> 不用担心失败——优秀的美女秘书是不会失手的。毕竟，一切尽在 NFF 服务之中♡
>
> 御主，那么——您委托的业务，从哪一份开始呢？

NFF Hotline 是一个基于 ADB、OpenCV 和 PySide6 的 FGO 自动化辅助工具，核心思路是：

- 通过 ADB 连接 Android 设备/模拟器
- 截图并对当前画面进行模板识别
- 根据 YAML 任务步骤决定下一步动作
- 通过 ADB 执行点击、滑动和其它输入操作
- 在桌面端统一管理设备、任务、日志和执行状态

它适合用于处理重复性较强、规则明确的游戏操作，并尽量通过识别画面来驱动流程，减少对玩家的精神污染。

> 使用范围：本项目用于个人设备上的辅助研究与重复操作自动化。请遵守游戏服务条款、当地法律以及账号安全要求，不要用于绕过安全机制或影响其他玩家。

## 主要功能

### 1. ADB 设备连接与控制

- 连接本地 Android 设备或模拟器
- 自动探测可用的 ADB 设备
- 截取当前屏幕并保存图片
- 通过坐标点击、滑动等方式执行操作
- 监控设备状态与断开事件

### 2. 模板识别引擎

> **分辨率要求**：内置模板均以 1280×720 分辨率采集，任务中的 `region` 坐标也以 1280×720 为基准。模板匹配不做任何缩放，请将设备（模拟器或真机）分辨率固定为 **1280×720** ，其他分辨率下识别会失败。

- 基于 OpenCV 的模板匹配识别 UI 元素
- 支持全屏识别和 ROI（感兴趣区域）识别
- 支持单模板识别和多模板识别
- 支持按置信度排序、索引点击和重复匹配处理
- 可配置识别区域、重试间隔和超时
- 每步识别都会在日志输出命中数量、坐标与置信度，便于排查点错位置的问题

### 3. YAML 任务系统

- 任务步骤以 YAML 配置，放在 `data/quests/`
- 每个步骤都可以定义模板、区域、等待、重试与超时
- 支持 `single` / `multi` / `none` 三种识别模式
- 支持 `Enemy1` / `Enemy2` / `Enemy3` 等内置坐标点（`Center` 为内部保留常量，yaml 不允许编写）
- 任务执行器会按顺序执行，直到目标出现、点击成功或任务失败
- **从者档案**：技能 / 选目标 / 宝具用角色引用（`skill: 所长/2` 等），由 `data/servants/` 下的档案解析为模板，可用 `scripts/data/servant.py` 生成档案骨架
- 推荐用内置标准周回（`type: flow`）编写任务：`troop` 字段声明队伍位次，技能条目按位次自动限定技能栏分区，避免共享图标跨从者误点；手写 `nodes` 节点图（`type: nodes`）客制化程度高但编写难度大，用于特殊流程，编写规则见 [docs/task-yaml.md](docs/task-yaml.md)

### 4. 桌面化执行界面

- 设备选择与连接控制
- 任务列表与任务详情查看
- 实时日志与状态反馈
- 执行任务前可设置重复执行次数（1 到 9999 次），并可勾选「使用苹果」
- 执行过程中显示当前执行次数与总次数
- 暂停、继续、停止等运行控制
- 任务执行过程中可查看当前识别结果和动作状态

### 5. 任务脚本与调试工具

- `scripts/` 目录下的脚本属于开发辅助工具，不参与正式项目构成
- 这些脚本用于在开发过程中抓取屏幕、生成/校验模板、调试识别逻辑
- 正式项目功能由 `src/nffhotline/` 和 `assets/` 负责，而不是脚本目录本身
- 开发者可在需要时手动运行脚本来补充 `assets/template/`，并据此迭代任务配置

## 目录结构

```text
.
├── main.py                  # 程序入口
├── pyproject.toml           # uv / Python 依赖配置
├── README.md                # 项目说明
├── docs/
│   └── task-yaml.md         # 任务 YAML 编写规则
├── data/
│   ├── servants/            # 从者档案（角色引用 → 技能/立绘/宝具模板）
│   └── task/                # YAML 任务配置
├── src/
│   └── nffhotline/
│       ├── __init__.py
│       ├── core/
│       │   ├── task_executor.py
│       │   ├── task_loader.py
│       │   ├── task_schema.py
│       │   ├── servants.py          # 从者档案解析（技能/选目标/宝具引用）
│       │   ├── graph_runner.py      # 节点图任务执行
│       │   ├── flows.py             # 内置标准周回 flow 展开（troop 分区 / 苹果节点）
│       │   └── ...
│       ├── ui/
│       │   ├── qml/                 # QML 界面源文件（Theme/Icons 单例 + 组件 + 视图）
│       │   ├── qml_bridge/          # QML 引擎启动 + Python↔QML 桥接
│       │   ├── runtime/             # worker 线程与执行状态仓
│       │   └── common/              # FGO 配色常量、质感背景绘制核心
│       └── utils/
│           ├── adb_device.py
│           ├── paths.py
│           ├── recognizer.py
│           └── screen.py            # 帧来源：截屏 + 帧缓存
├── assets/
│   ├── platform-tools/
│   └── template/
├── scripts/
│   ├── scap.py              # 开发用截图脚本，生成模板或校验画面
│   ├── check.py             # 检查屏幕与模板的最高匹配度
│   ├── servant.py           # 从 fgo.wiki 生成从者档案骨架
│   └── ...                  # 其它开发辅助脚本
└── uv.lock
```

## 运行方式

本项目使用 Python 3.13 与 uv 管理依赖。

### 安装依赖

```powershell
uv sync
```

### 启动桌面应用

```powershell
uv run nffhotline
```

### 打包 Windows 程序

确保已安装依赖并配置好 Visual Studio C++ 编译环境后，执行：

```powershell
.\scripts\nuitka.ps1
```

打包版本默认不显示控制台。如果启动失败，会在 exe 同目录生成 `startup-error.log`，同时弹出错误详情窗口；请根据该文件排查缺少的资源或运行库问题。

### 开发期间的辅助脚本

```powershell
uv run scripts/scap.py [port]
```

功能是截图并放置在`assets/template/` 如果本机只有一个 ADB 设备，可省略端口；如果有多个设备，请显式指定端口来区分。

检查当前屏幕与指定模板图像的最高矩阵匹配度：

```powershell
uv run scripts/check.py "Path to template image"
```

脚本会截取一次当前屏幕，使用 OpenCV `TM_CCOEFF_NORMED` 在指定模板图像中查找最高匹配度，并输出匹配度及最佳匹配位置。默认要求只有一个在线 ADB 设备；多设备时可使用序列号明确指定：

```powershell
uv run scripts/check.py "Path to template image" --device SERIAL
```

### 设置任务执行次数

在任务详情区域点击“执行”后，可在弹窗中输入执行次数，范围为 1 到 9999 次。这里的次数表示完整任务的重复次数，每次都会从第一个步骤重新开始执行。

弹窗中可勾选「使用苹果」：进入副本需要消耗体力，体力不足时游戏会弹出苹果选择窗——勾选后自动按**银苹果优先**点苹果补体力继续刷；不勾选则结束任务，并在状态栏显示实际完成的轮数。

运行期间，状态栏会显示当前执行次数与总次数，并可使用“暂停”、“继续”或“停止”控制任务。任务执行失败或设备断开时会提前终止后续执行。

## 任务 YAML

任务配置位于 `data/quests/`，推荐用内置标准周回编写（`type: flow`，连刷次数由 UI 的「执行次数」输入驱动）：`troop` 字段按位次声明队伍（如 `troop: [所长, 摩根, 杀狐]`），`skill` 条目写角色引用（`skill: 杀狐/3`），由 `data/servants/` 从者档案解析为技能池模板并自动限定该位次的技能栏分区——技能池图标全队通用，不分区会跨从者误点；`np` 条目写角色引用（`np: 梣`），自动限定该位次的宝具卡槽分区；同名从者占两位次（自出 + 助战）时用 `1号位所长/2` 这样的前缀消歧。特殊流程可手写 `nodes` 节点图（`type: nodes`），客制化程度高但编写难度大。完整编写规则、字段说明与示例见 [docs/task-yaml.md](docs/task-yaml.md)。

## 屏幕帧复用

所有识别共用按设备注册的帧来源（`utils/screen.py`），一次截屏可被多次识别复用：

- **原始格式截屏**：`screencap` 不带 `-p`，跳过设备端 PNG 编码与主机端解码；解析失败时自动回退 PNG 并记住，后续不再尝试原始格式
- **帧缓存**：识别只读缓存帧；点击成功后由执行器立即失效，重试循环每轮也强制刷新，语义与旧版"每次识别都截屏"一致
- **图模式额外收益**：一轮访问按序尝试全部候选时共用同一帧截图

## 开发上手建议

### 1. 先理解主流程

这套项目的核心链路可以概括为：

`ADB 连接 / 屏幕截图 -> 模板识别 -> 任务步骤执行 -> 点击/滑动 -> 游戏状态变化`

主要代码入口：

- `main.py`：程序启动入口
- `src/nffhotline/__init__.py`：导出 `main` 与常用执行函数
- `src/nffhotline/core/task_loader.py`：加载任务（flow 在此展开为节点图）
- `src/nffhotline/core/task_executor.py`：执行任务步骤
- `src/nffhotline/core/graph_runner.py`：沿节点图行走执行
- `src/nffhotline/core/flows.py`：内置标准周回 flow（troop 分区、苹果节点在此展开）
- `src/nffhotline/core/servants.py`：从者档案解析
- `src/nffhotline/utils/adb_device.py`：ADB 设备连接、点击、滑动和尺寸读取
- `src/nffhotline/utils/recognizer.py`：识别逻辑
- `src/nffhotline/ui/`：桌面端界面

### 2. 添加一个新任务

1. 确保队伍中的从者都有档案：缺档时用 `uv run scripts/data/servant.py <Mooncell页面名>` 生成骨架并补技能/立绘/宝具模板
2. 在 `data/quests/` 下新增 YAML 文件，`type: flow` 任务写好 `troop` 与每回合的 `skills` / `cards`
3. 将对应模板图片放进 `assets/template/`，确保与档案/YAML 中的模板名一致
4. 启动程序后在任务列表中选择并执行

### 3. 调整识别逻辑

- 识别逻辑主要在 `src/nffhotline/utils/recognizer.py`
- 区域逻辑与模板常量在 `task_schema.py` 等模块中处理
- 若需要修改点击方式、截图流程或设备操作，直接查看 `src/nffhotline/utils/adb_device.py`

### 4. 修改界面

- 主窗口入口：`src/nffhotline/ui/main_window.py`
- 任务列表面板：`task_panel.py`
- 任务详情/执行控制：`task_detail.py`
- 设备状态监控：`device_monitor.py`

### 5. 调试建议

- 先用 `scripts/scap.py` 抓取一张目标画面，作为模板或识别样本
- 把截图保存到 `assets/template/`，并按任务命名/归类，确保后续 YAML 中引用正确
- 先用小范围 `region` 测试识别，再扩大到完整任务
- 对于高风险或流程变化较大的一步，先单步调试，避免直接全流程执行
- `scripts/` 中的内容用于开发者在调试时临时使用，不应被当成正式运行入口或核心应用功能

## 说明

这个仓库更像一个“可扩展的自动化脚本框架 + 桌面执行器”，而不是一个标准的业务型 Python 项目。开发时更重要的是：

- 任务配置是否准确
- 模板识别是否稳定
- ADB 操作是否可靠
- 程序在设备状态异常时是否能安全停止

如果你是想在这个仓库上继续开发，最值得优先看的几个文件是：

- `main.py`
- `src/nffhotline/__init__.py`
- `src/nffhotline/core/task_executor.py`
- `src/nffhotline/core/task_loader.py`
- `src/nffhotline/utils/recognizer.py`
- `data/quests/`
- `assets/template/`

## 许可证与素材声明

除另有说明外，本项目中由项目作者创作并拥有相应权利的源代码，采用 [MIT License](LICENSE) 授权。

以下内容不在上述 MIT 授权范围内，仍受其原始权利人或原始许可证约束：

- `assets/template/` 中与 Fate/Grand Order 相关的截图、识别模板和游戏素材
- `data/quests/` 中基于游戏内容制作的任务配置及相关素材
- `assets/platform-tools/` 中的 Android Platform Tools 及其附带文件
- 项目依赖、第三方库和第三方资源

本项目是非官方的个人研究与自动化工具，与 Fate/Grand Order、其开发者或发行方不存在隶属、授权或合作关系。使用者应自行确认相关游戏服务条款、素材使用权限以及所在地区的法律要求，并自行承担使用本项目产生的风险。

除 MIT 许可证明确授予的权利外，本项目不授予任何游戏名称、商标、角色、画面或其他第三方内容的权利。
